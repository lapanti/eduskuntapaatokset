"""Compare the avoindata votes stored in the database with what api.eduskunta.fi says.

Offline apart from the vote datasets, which come from the cache (``load api-votes`` fetches them).
Votes are matched on the natural key (session year, session number, vote number), never on id:
the new API has no ``AanestysId``. For every matched vote it compares the annulled flag, the
totals, the title, the matter, the start time and, where avoindata MP rows exist, each MP's
choice and group code by ``person_id``. Nothing is written; differences are counted and listed.
"""

from __future__ import annotations

import re
import sqlite3
from collections import Counter, defaultdict
from datetime import UTC, datetime

from eduskuntapaatokset.api_votes import fi, mp_rows, natural_key, vote_row

_WS = re.compile(r"\s+")
TOTALS = ("jaa", "ei", "tyhjia", "poissa", "total")


def _norm(s: str | None) -> str:
    return _WS.sub(" ", s or "").strip()


def _start_relation(db_started: str | None, api_started: str | None) -> str:
    """How avoindata's naive ``started_at`` relates to the API's offset time."""
    if not db_started or not api_started:
        return "missing"
    api = datetime.fromisoformat(api_started)
    db = datetime.fromisoformat(db_started.replace(" ", "T"))
    if db.tzinfo is None:
        if db.replace(microsecond=0) == api.astimezone(UTC).replace(
                tzinfo=None, microsecond=0):
            return "utc"
        if db.replace(microsecond=0) == api.replace(tzinfo=None, microsecond=0):
            return "local"
    return "differs"


def reconcile(conn: sqlite3.Connection, api_votes: list[dict], *,
              until: str | None = None) -> dict:
    """*api_votes*: the ``aanestys`` objects of the years compared. *until*: last avoindata
    session date (votes after it are counted as ``api_after_snapshot``, not as gaps)."""
    until = until or conn.execute(
        "SELECT max(session_date) FROM votes WHERE source = 'avoindata'").fetchone()[0]
    years = {int(a["istuntovpvuosi"]) for a in api_votes}
    db = {(r["session_year"], r["session_number"], r["vote_number"]): r for r in conn.execute(
        f"SELECT * FROM votes WHERE source = 'avoindata' AND session_year IN "
        f"({','.join('?' * len(years))})", sorted(years))}
    out: dict = {"until": until, "years": sorted(years), "api_votes": len(api_votes),
                 "db_votes": len(db), "matched": 0, "api_after_snapshot": 0}
    lists: dict[str, list] = defaultdict(list)
    counts: Counter = Counter()
    seen = set()
    for a in api_votes:
        key = natural_key(a)
        r = db.get(key)
        if r is None:
            started = a.get("aanestysalkuaika") or ""
            if until and started[:10] > until:
                out["api_after_snapshot"] += 1
            else:
                lists["api_only"].append({"vote_key": a["id"],
                                          "annulled": bool(a.get("aanestysmitatoity")),
                                          "mp_rows": len(a.get("aanestystapahtumat") or []),
                                          "title": fi(a.get("aanestysotsikko"))})
            continue
        seen.add(key)
        out["matched"] += 1
        new = vote_row(a, r["vote_id"], "")
        if bool(r["annulled"]) != bool(new["annulled"]):
            lists["annulled_differs"].append({"vote_key": a["id"], "vote_id": r["vote_id"],
                                              "avoindata": r["annulled"],
                                              "api": new["annulled"]})
        diff = {c: (r[c], new[c]) for c in TOTALS if (r[c] or 0) != (new[c] or 0)}
        if diff:
            lists["totals_differ"].append({"vote_key": a["id"], "vote_id": r["vote_id"],
                                           **{c: list(v) for c, v in diff.items()}})
        if r["language"] == "fi" and _norm(r["title"]) != _norm(new["title"]):
            counts["title_differs"] += 1
            lists["title_differs"].append({"vote_key": a["id"], "avoindata": r["title"],
                                           "api": new["title"]})
        if _norm(r["matter"]) != _norm(new["matter"]):
            counts["matter_differs"] += 1
            lists["matter_differs"].append({"vote_key": a["id"], "avoindata": r["matter"],
                                            "api": new["matter"]})
        counts[f"started_at_{_start_relation(r['started_at'], new['started_at'])}"] += 1
        if r["session_date"] != new["session_date"]:
            counts["session_date_differs"] += 1
        _compare_mp(conn, r, a, lists, counts)
    for key, r in db.items():
        if key not in seen:
            lists["db_only"].append({"vote_id": r["vote_id"], "key": "-".join(map(str, key)),
                                     "language": r["language"], "annulled": r["annulled"]})
    out["counts"] = dict(sorted(counts.items()))
    out["lists"] = {k: v for k, v in sorted(lists.items())}
    out["summary"] = {k: len(v) for k, v in out["lists"].items()}
    return out


def _compare_mp(conn, r, a, lists, counts) -> None:
    old = conn.execute("SELECT person_id, choice, group_code FROM mp_votes WHERE vote_id = ?",
                       (r["vote_id"],)).fetchall()
    if not old:
        counts["mp_no_avoindata_rows"] += 1
        return
    new = mp_rows(a, r["vote_id"])
    o = {x["person_id"]: (x["choice"], x["group_code"]) for x in old}
    n = {x["person_id"]: (x["choice"], x["group_code"]) for x in new}
    counts["mp_votes_compared"] += 1
    counts["mp_rows_compared"] += len(o.keys() & n.keys())
    only_old, only_new = sorted(o.keys() - n.keys(), key=str), sorted(n.keys() - o.keys(), key=str)
    choice = sorted(p for p in o.keys() & n.keys() if o[p][0] != n[p][0])
    group = sorted(p for p in o.keys() & n.keys() if o[p][1] != n[p][1])
    if len(old) != len(o) or len(new) != len(n):
        counts["mp_duplicate_person_rows"] += 1
    if only_old or only_new or choice:
        lists["mp_differs"].append({"vote_key": a["id"], "vote_id": r["vote_id"],
                                    "only_avoindata": only_old, "only_api": only_new,
                                    "choice_differs": [[p, o[p][0], n[p][0]] for p in choice]})
        counts["mp_choice_rows_differ"] += len(choice)
    else:
        counts["mp_votes_identical"] += 1
    if group:
        counts["mp_group_code_rows_differ"] += len(group)
        counts["mp_group_code_pairs:" + ",".join(sorted({f"{o[p][1]}→{n[p][1]}"
                                                         for p in group}))] += 1
