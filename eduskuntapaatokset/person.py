"""One MP's voting record from what is stored: totals, absence, party line, deviations.

Read-only and offline: opens its own ``mode=ro`` connection, because ``db.connect`` applies the
schema (a write), and never builds a ``Client``. Identity is ``person_id``
(``EdustajaHenkiloNumero``); a name only resolves to one through ``members``, by the exact match in
``NAME_RULE``, recorded in ``_meta``, and several matches are an error, never a pick.

Counted votes are the MP's rows in Finnish roll calls that are not annulled and whose per-MP rows
add up to the vote's totals (``mp_vote_loads.counts_match = 1``); the rest are counted in
``excluded``, and each mismatched or malformed one is listed in ``dq``. His group in a vote is his
own ``mp_votes.group_code`` there. ``member_groups`` codes do not map onto vote codes for the
small groups (``uv01`` is ``uv``, ``si`` and ``sin``; ``pg60`` is ``erk``; ``kp02`` is ``kp`` and
``tl``), so they only name the group, joined on ``norm_group``.
"""

from __future__ import annotations

import json
import re
import sqlite3
import statistics
from collections import Counter, defaultdict
from pathlib import Path

from eduskuntapaatokset import __version__
from eduskuntapaatokset.mp_votes import CHOICES

PRESENT = ("Jaa", "Ei", "Tyhjää")
# Eduskuntaryhmään kuulumaton (member_groups pg60): non-attached MPs share a code, not a line
NON_GROUPS = frozenset({"erk"})
# an MP who sat a few weeks has a rate over a handful of votes; such rates stay out of the median
MIN_PEER_N = 100
EXCLUDED = ("annulled", "counts_mismatch", "duplicate_rows", "unknown_choice")
NAME_RULE = ("exact match, ignoring case and spacing, of first_name or full_first_names plus "
             "last_name, in either order, against members")

DEFINITIONS = {
    "counted": "Finnish roll-call votes with his row, on or after `since`, not annulled and with "
               "per-MP rows that add up to the vote's own totals (counts_match = 1). `excluded` "
               "counts the others; each one other than an annulled vote is listed in `dq`.",
    "absence_rate": "poissa / votes, over counted votes.",
    "party_line": "For each counted vote he was present in (Jaa, Ei or Tyhjää), the line is the "
                  "plurality of Jaa/Ei/Tyhjää among the present members of his group in that "
                  "vote, him included: the per-group tally on the result page. His group is his "
                  "own mp_votes.group_code in that vote. No other member present: no_line. A "
                  "tied plurality: ties, so a two-member group can agree or tie but never "
                  "deviate. erk (non-attached) or no code: no_group. present = n + ties + "
                  "no_line + no_group; rate = deviations / n.",
    "group_median_rate": f"Median of the same rate for every MP of `group` with at least "
                         f"{MIN_PEER_N} lines, over the counted votes in which he sat in that group; "
                         "group_mps is how many MPs that is, him included.",
    "group_counts": "His group's Jaa/Ei/Tyhjää/Poissa in that vote, him included.",
}
CALLER_MUST = [
    ("A raw Jaa is not 'in favour': jaa_label/ei_label say what Jaa and Ei meant, from the "
     "minutes (evidence is the sentence verbatim). Null labels mean the direction is unknown."),
    ("A deviation is a vote against his group's majority in that vote, not against a party "
     "position or programme; read the labels and the minutes before calling it a rebellion."),
    "Poissa is absence, never opposition; nothing is imputed.",
    ("absence_rate includes ministerial periods (member.minister_posts), when plenary votes are "
     "often missed for government work; no minister-period split is computed."),
    ("member.minister and member.party are the API's columns, current MPs only; use "
     "member.minister_posts and member.groups."),
    "Cite result_url or minutes_url for every claim about a vote.",
]
DQ_DETAIL = {
    "counts_mismatch": "The vote's per-MP rows do not add up to its own totals (check_note); it "
                       "is left out of every figure. His row is as the source gives it.",
    "duplicate_rows": "He has more than one row in this vote; it is left out of every figure.",
    "unknown_choice": "His choice is none of Jaa, Ei, Tyhjää, Poissa; the vote is left out of "
                      "every figure.",
    "not_in_members": "person_id has votes but no members row.",
    "votes_not_loaded": "Finnish votes in the window without an mp_votes load: his record may "
                        "be short by up to this many votes.",
}

_MY_VOTES = """
SELECT m.vote_id, m.group_code, m.choice, v.annulled, l.counts_match, l.check_note,
       v.session_date, v.matter, v.title, v.item_title, v.jaa_label, v.ei_label,
       v.direction_note, v.evidence, v.minutes_url, v.result_url
FROM mp_votes m
JOIN votes v ON v.vote_id = m.vote_id
JOIN mp_vote_loads l ON l.vote_id = m.vote_id
WHERE m.person_id = :pid AND (:since IS NULL OR v.session_date >= :since)
ORDER BY v.started_at, m.vote_id
"""
# lower(trim()) is vote_group(); mp_votes codes carry no digits, so it is also norm_group()
_GROUP_ROWS = ("SELECT vote_id, person_id, choice FROM mp_votes "
               "WHERE vote_id IN (SELECT value FROM json_each(:votes)) "
               "AND lower(trim(group_code)) = :group")
_CHILDREN = (("terms", "member_terms"), ("districts", "member_districts"),
             ("groups", "member_groups"), ("minister_posts", "member_minister_posts"))


class AmbiguousName(Exception):
    """A name matches more than one member; ``candidates`` lists them."""

    def __init__(self, name: str, candidates: list[dict]):
        super().__init__(f"{name!r} matches {len(candidates)} members")
        self.candidates = candidates


def connect_ro(db_path: Path) -> sqlite3.Connection:
    """Open an existing database read-only: never creates, migrates or writes it."""
    path = Path(db_path).resolve()
    if not path.is_file():
        raise FileNotFoundError(f"no database at {path}")
    conn = sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)
    conn.row_factory = sqlite3.Row
    return conn


def vote_group(code: str | None) -> str | None:
    """The group of an ``mp_votes`` row: its code lowercased (``AT`` and ``at`` are one)."""
    return (code or "").strip().lower() or None


def norm_group(code: str | None) -> str | None:
    """A code comparable across tables: ``kok01`` (member_groups) and ``kok`` (mp_votes) → ``kok``."""
    return re.sub(r"\d+$", "", vote_group(code) or "") or None


def _fold(s: str) -> str:
    return " ".join(s.split()).casefold()


def _rate(part: int, whole: int) -> float | None:
    return round(part / whole, 4) if whole else None


def find_members(conn: sqlite3.Connection, name: str) -> list[dict]:
    """Members whose name matches *name* by ``NAME_RULE``."""
    wanted = _fold(name)
    found = []
    for r in conn.execute("SELECT person_id, first_name, full_first_names, last_name, birth_year "
                          "FROM members ORDER BY person_id"):
        last = r["last_name"]
        forms = {_fold(f"{first} {last}") for first in (r["first_name"], r["full_first_names"])
                 if first}
        forms |= {_fold(f"{last} {first}") for first in (r["first_name"], r["full_first_names"])
                  if first}
        if wanted in forms:
            found.append(dict(r))
    return found


def member_record(conn: sqlite3.Connection, person_id: int) -> dict | None:
    """The ``members`` row and its child tables, or None."""
    row = conn.execute("SELECT * FROM members WHERE person_id = ?", (person_id,)).fetchone()
    if row is None:
        return None
    member = dict(row)
    del member["loaded_at"]
    for key, table in _CHILDREN:
        member[key] = [{k: v for k, v in dict(r).items() if k != "person_id"} for r in
                       conn.execute(f"SELECT * FROM {table} WHERE person_id = ? "
                                    "ORDER BY start_date, rowid", (person_id,))]
    return member


def coverage(conn: sqlite3.Connection, since: str | None) -> dict:
    """What the database holds in the window, and when each table was last loaded."""
    def one(sql: str):
        return conn.execute(sql, {"since": since}).fetchone()[0]

    window = "(:since IS NULL OR session_date >= :since)"
    return {
        "fi_votes": one(f"SELECT count(*) FROM votes WHERE language = 'fi' AND {window}"),
        "not_loaded": one(f"SELECT count(*) FROM votes WHERE language = 'fi' AND {window} "
                          "AND vote_id NOT IN (SELECT vote_id FROM mp_vote_loads)"),
        "not_finnish": one(f"SELECT count(*) FROM votes WHERE language != 'fi' AND {window}"),
        "data_loaded_at": {"members": one("SELECT max(loaded_at) FROM members"),
                           "votes": one("SELECT max(loaded_at) FROM votes"),
                           "mp_votes": one("SELECT max(loaded_at) FROM mp_vote_loads")},
    }


def _classify(rows: list[sqlite3.Row]) -> tuple[list[sqlite3.Row], dict, list[dict]]:
    """His rows → (counted rows, excluded counts, dq entries)."""
    by_vote: dict[int, list[sqlite3.Row]] = {}
    for r in rows:
        by_vote.setdefault(r["vote_id"], []).append(r)
    counted, excluded, dq = [], dict.fromkeys(EXCLUDED, 0), []
    for vote_id, same in by_vote.items():
        r = same[0]
        if r["annulled"]:
            kind = "annulled"
        elif not r["counts_match"]:
            kind = "counts_mismatch"
        elif len(same) > 1:
            kind = "duplicate_rows"
        elif r["choice"] not in CHOICES:
            kind = "unknown_choice"
        else:
            counted.append(r)
            continue
        excluded[kind] += 1
        if kind != "annulled":
            dq.append({"kind": kind, "vote_id": vote_id, "session_date": r["session_date"],
                       "choice": "/".join(x["choice"] for x in same),
                       "check_note": r["check_note"], "result_url": r["result_url"],
                       "detail": DQ_DETAIL[kind]})
    return counted, excluded, dq


def _line(tally: Counter) -> tuple[str | None, str | None]:
    """The group's line in one vote: (choice, None), or (None, "no_line" | "ties")."""
    present = {c: tally[c] for c in PRESENT}
    if sum(present.values()) < 2:
        return None, "no_line"
    top = max(present.values())
    leaders = [c for c, n in present.items() if n == top]
    return (leaders[0], None) if len(leaders) == 1 else (None, "ties")


def _group_pass(conn: sqlite3.Connection, group: str, tenure: list[int], person_id: int,
                min_peer_n: int) -> tuple[dict, list[tuple[int, str, Counter]]]:
    """His line counts in *group* over the votes in *tenure*, the group's median rate over the
    same votes, and his deviations as (vote_id, line, group tally)."""
    rows = conn.execute(_GROUP_ROWS, {"votes": json.dumps(tenure), "group": group}).fetchall()
    tally: dict[int, Counter] = defaultdict(Counter)
    for r in rows:
        tally[r["vote_id"]][r["choice"]] += 1
    lines = {vote_id: _line(t) for vote_id, t in tally.items()}
    per_mp: dict[int, list[int]] = defaultdict(lambda: [0, 0])  # person_id → [n, deviations]
    mine = dict.fromkeys(("present", "n", "deviations", "ties", "no_line"), 0)
    deviations = []
    for r in rows:
        pid, choice = r["person_id"], r["choice"]
        if pid is None or choice not in PRESENT:
            continue
        line, why = lines[r["vote_id"]]
        if pid == person_id:
            mine["present"] += 1
            mine[why or "n"] += 1
            if line is not None and choice != line:
                mine["deviations"] += 1
                deviations.append((r["vote_id"], line, tally[r["vote_id"]]))
        if line is not None:
            per_mp[pid][0] += 1
            per_mp[pid][1] += choice != line
    rates = [dev / n for n, dev in per_mp.values() if n >= min_peer_n]
    return {**mine, "rate": _rate(mine["deviations"], mine["n"]),
            "group_median_rate": round(statistics.median(rates), 4) if rates else None,
            "group_mps": len(rates)}, deviations


def _deviation(r: sqlite3.Row, group: str, line: str, tally: Counter) -> dict:
    return {"vote_id": r["vote_id"], "session_date": r["session_date"], "matter": r["matter"],
            "title": r["title"], "item_title": r["item_title"], "choice": r["choice"],
            "group": group, "group_majority": line,
            "group_counts": {col: tally[choice] for choice, col in CHOICES.items()},
            "jaa_label": r["jaa_label"], "ei_label": r["ei_label"],
            "direction_note": r["direction_note"], "evidence": r["evidence"],
            "minutes_url": r["minutes_url"], "result_url": r["result_url"]}


def party_line(conn: sqlite3.Connection, counted: list[sqlite3.Row], person_id: int,
               names: dict[str, str], min_peer_n: int = MIN_PEER_N) -> tuple[dict, list[dict]]:
    """Party-line summary over *counted*, per group and in all, and the deviations in vote order.

    ``group`` (and its median) is the group he was present in most; ``groups`` has each one.
    """
    tenure: dict[str, list[sqlite3.Row]] = {}
    no_group = 0
    for r in counted:
        group = vote_group(r["group_code"])
        if group is None or group in NON_GROUPS:
            no_group += r["choice"] in PRESENT
        else:
            tenure.setdefault(group, []).append(r)
    by_vote = {r["vote_id"]: r for r in counted}
    order = {r["vote_id"]: i for i, r in enumerate(counted)}
    groups, deviations = [], []
    for group, rows in tenure.items():
        stats, devs = _group_pass(conn, group, [r["vote_id"] for r in rows], person_id,
                                  min_peer_n)
        groups.append({"group": group, "name": names.get(norm_group(group)), **stats,
                       "first_vote": rows[0]["session_date"], "last_vote": rows[-1]["session_date"]})
        deviations += [_deviation(by_vote[v], group, line, t) for v, line, t in devs]
    deviations.sort(key=lambda d: order[d["vote_id"]])
    primary = max(groups, key=lambda g: (g["present"], g["last_vote"]), default=None)
    total = {k: sum(g[k] for g in groups) for k in ("present", "n", "deviations", "ties",
                                                     "no_line")}
    return {
        "group": primary["group"] if primary else None,
        "group_name": primary["name"] if primary else None,
        "present": total["present"] + no_group,
        "n": total["n"],
        "deviations": total["deviations"],
        "rate": _rate(total["deviations"], total["n"]),
        "ties": total["ties"],
        "no_line": total["no_line"],
        "no_group": no_group,
        "group_median_rate": primary["group_median_rate"] if primary else None,
        "group_mps": primary["group_mps"] if primary else None,
        "groups": groups,
    }, deviations


def person_record(conn: sqlite3.Connection, *, person_id: int | None = None,
                  name: str | None = None, since: str | None = None, db: str | None = None,
                  min_peer_n: int = MIN_PEER_N) -> dict:
    """The whole record for one person, by *person_id* or *name* (raises ``AmbiguousName``).

    Someone who is neither in ``members`` nor in ``mp_votes`` gets ``member: None`` and empty
    figures; a member without votes in the window gets zero totals.
    """
    resolved: dict = {"by": "person_id", "person_id": person_id}
    if name is not None:
        found = find_members(conn, name)
        if len(found) > 1:
            raise AmbiguousName(name, found)
        person_id = found[0]["person_id"] if found else None
        resolved = {"by": "name", "person_id": person_id, "rule": NAME_RULE,
                    "matches": len(found)}
    cov = coverage(conn, since)
    record = {
        "_meta": {"command": "person", "version": __version__, "db": db,
                  "query": {"person_id": None if name is not None else person_id, "name": name,
                            "since": since},
                  "resolved": resolved, "coverage": cov, "definitions": DEFINITIONS,
                  "caller_must": CALLER_MUST},
        "member": None, "totals": None, "absence_rate": None, "excluded": None,
        "party_line": None, "deviations": [], "dq": [],
    }
    if person_id is None:
        return record
    member = member_record(conn, person_id)
    rows = conn.execute(_MY_VOTES, {"pid": person_id, "since": since}).fetchall()
    if member is None and not rows:
        return record
    counted, excluded, dq = _classify(rows)
    if member is None:
        dq.insert(0, {"kind": "not_in_members", "person_id": person_id,
                      "detail": DQ_DETAIL["not_in_members"]})
    if cov["not_loaded"]:
        dq.append({"kind": "votes_not_loaded", "count": cov["not_loaded"],
                   "detail": DQ_DETAIL["votes_not_loaded"]})
    choices = Counter(r["choice"] for r in counted)
    names = {norm_group(g["code"]): g["name"] for g in (member or {}).get("groups", [])}
    line, deviations = party_line(conn, counted, person_id, names, min_peer_n)
    record.update(
        member=member,
        totals={"votes": len(counted), **{col: choices[c] for c, col in CHOICES.items()},
                "first_vote": counted[0]["session_date"] if counted else None,
                "last_vote": counted[-1]["session_date"] if counted else None},
        absence_rate=_rate(choices["Poissa"], len(counted)),
        excluded=excluded, party_line=line, deviations=deviations, dq=dq,
    )
    return record
