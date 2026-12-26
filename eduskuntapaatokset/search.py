"""Search votes, speeches and written questions by topic, matter, date and group.

Read-only and offline, on a ``person.connect_ro`` connection. A topic is a plain substring, matched
in Python because SQLite's ``LIKE`` does not fold å, ä and ö. Matches are returned as the source
gives them: a vote carries its labels, evidence and raw per-group counts, and is never read as for
or against the topic.
"""

from __future__ import annotations

import json
import re
import sqlite3
from collections import Counter, defaultdict

from eduskuntapaatokset import __version__
from eduskuntapaatokset.mp_votes import CHOICES
from eduskuntapaatokset.person import norm_group

KINDS = ("votes", "speeches", "questions")
DEFAULT_LIMIT = 50
EXCERPT_CHARS = 160  # on each side of the first hit

DEFINITIONS = {
    "topic": "Case-insensitive substring, any run of whitespace equal to any other. Every topic "
             "must occur in the same record, in any of its searched columns; with `any`, one is "
             "enough. `matched_in` lists the columns with a hit.",
    "searched": "votes: title, item_title, jaa_label, ei_label. speeches: item_title, "
                "matter_title, text. questions: title.",
    "matter": "The eduskunta id of the matter, exact, with or without its trailing ' vp'. A "
              "written question is its own matter.",
    "group": "Group code without case, spacing or trailing digits. votes: some MP of the group "
             "has a row in the vote, and group_counts holds that group only. speeches: the "
             "speaker's group. questions: the first signer's group.",
    "group_counts": "Jaa/Ei/Tyhjää/Poissa per group, counted from the per-MP rows; empty when they "
                    "are not loaded. counts_match = 0 means they do not add up to the totals.",
    "total": "All matches; `returned` is how many are listed, newest first, up to `limit`.",
    "by_group": "All matches per group; null is a record without a group code.",
    "without_group": "With `group`: records that match otherwise but carry no group code, such as "
                     "ministers' speeches. They are not in `total`.",
}
CALLER_MUST = [
    ("A raw Jaa is not 'in favour': jaa_label/ei_label say what Jaa and Ei meant, from the "
     "minutes (evidence is the sentence verbatim). Null labels mean the direction is unknown."),
    ("A vote that matches a topic is not a vote on the topic: many are on a detail or a "
     "resolution. Read the labels and the minutes before saying what a group voted on."),
    "Poissa is absence, never opposition; nothing is imputed.",
    "Leave annulled votes and votes with counts_match = 0 out of any figure.",
    ("No match is not evidence of silence: words inflect, matters pass without a roll call, and "
     "the data ends at coverage.last_date. Search the stem and its variants (`any`)."),
    "An excerpt is not a quotation: read the whole speech at source_url or minutes_url.",
    "Cite result_url, minutes_url or source_url for every claim.",
]

# kind → table, date column, columns searched, SELECT list
_SPECS = {
    "votes": ("votes", "session_date", ("title", "item_title", "jaa_label", "ei_label"),
              ("vote_id, session_date, matter, title, item_title, item_stage, annulled, language, "
              "jaa, ei, tyhjia, poissa, jaa_label, ei_label, direction_note, evidence, "
              "matter_url, minutes_url, result_url")),
    "speeches": ("speeches", "session_date", ("item_title", "matter_title", "text"),
                 ("speech_id, session_date, matter, matter_title, item_title, type_code, type_name, "
                 "person_id, first_name, last_name, speaker_role, speaker_group, text, "
                 "minutes_url, source_url")),
    "questions": ("written_questions", "submitted_date", ("title",),
                  ("question_id, submitted_date, title, person_id, first_name, last_name, "
                  "group_code, other_signers, status, answer_id, answer_date, answered_by_title, "
                  "matter_url, source_url")),
}
_ORDER = {"votes": "started_at DESC, vote_id DESC",
          "speeches": "session_date DESC, started_at DESC, speech_id DESC",
          "questions": "submitted_date DESC, number DESC"}
_MATTER_COLUMN = {"votes": "matter", "speeches": "matter", "questions": "question_id"}
_GROUP_COLUMN = {"speeches": "speaker_group", "questions": "group_code"}


class UnknownGroup(Exception):
    """A group code that no record carries; ``known`` lists those that some record does."""

    def __init__(self, group: str, known: list[str]):
        super().__init__(f"no group {group!r}; known: {', '.join(known)}")
        self.known = known


def topic_pattern(topic: str) -> re.Pattern:
    """*topic* as a case-insensitive literal whose whitespace matches any whitespace."""
    return re.compile(r"\s+".join(map(re.escape, topic.split())), re.IGNORECASE)


def known_groups(conn: sqlite3.Connection) -> list[str]:
    codes = {norm_group(r[0]) for table, col in (("mp_votes", "group_code"),
                                                 ("speeches", "speaker_group"),
                                                 ("written_questions", "group_code"))
             for r in conn.execute(f"SELECT DISTINCT {col} FROM {table}")}
    return sorted(codes - {None})


def matched_columns(row: sqlite3.Row, columns: tuple[str, ...], patterns: list[re.Pattern],
                    any_topic: bool) -> list[str] | None:
    """The columns of *row* with a hit, or None if the row does not match."""
    if not patterns:
        return []
    hit_columns, found = set(), 0
    for p in patterns:
        cols = [c for c in columns if row[c] and p.search(row[c])]
        found += bool(cols)
        hit_columns.update(cols)
    if found < (1 if any_topic else len(patterns)):
        return None
    return [c for c in columns if c in hit_columns]


def excerpt(text: str | None, patterns: list[re.Pattern]) -> str | None:
    """*text* around its first hit, or its beginning; ``…`` marks each cut."""
    if not text:
        return None
    hits = [m for p in patterns if (m := p.search(text))]
    first = min(hits, key=lambda m: m.start(), default=None)
    start = max(0, first.start() - EXCERPT_CHARS) if first else 0
    end = (first.end() if first else EXCERPT_CHARS) + EXCERPT_CHARS
    return ("…" if start else "") + text[start:end] + ("…" if end < len(text) else "")


def group_counts(conn: sqlite3.Connection, vote_ids: list[int]) -> dict[int, dict[str, dict]]:
    """vote_id → group → Jaa/Ei/Tyhjää/Poissa counts, from the per-MP rows."""
    counts: dict[int, dict] = defaultdict(dict)
    for vote_id, code, choice, n in conn.execute(
            "SELECT vote_id, group_code, choice, count(*) FROM mp_votes "
            "WHERE vote_id IN (SELECT value FROM json_each(?)) GROUP BY 1, 2, 3 ORDER BY 1, 2",
            (json.dumps(vote_ids),)):
        if choice in CHOICES:
            group = counts[vote_id].setdefault(norm_group(code) or "", dict.fromkeys(
                CHOICES.values(), 0))
            group[CHOICES[choice]] += n
    return counts


def _candidates(conn: sqlite3.Connection, kind: str, matter: str | None, since: str | None,
                until: str | None, speech_type: str | None):
    table, date, _, select = _SPECS[kind]
    where, params = [], {}
    if matter:
        ids = [matter] if re.search(r" (vp|rd)$", matter, re.IGNORECASE) else [f"{matter} vp", f"{matter} rd"]
        where.append(f"{_MATTER_COLUMN[kind]} COLLATE NOCASE IN "
                     "(SELECT value FROM json_each(:matters))")
        params["matters"] = json.dumps(ids)
    if since:
        where.append(f"{date} >= :since")
        params["since"] = since
    if until:
        where.append(f"{date} <= :until")
        params["until"] = until
    if speech_type and kind == "speeches":
        where.append("type_code = :speech_type")
        params["speech_type"] = speech_type
    return conn.execute(f"SELECT {select} FROM {table}"
                        + (f" WHERE {' AND '.join(where)}" if where else "")
                        + f" ORDER BY {_ORDER[kind]}", params)


def _votes(conn: sqlite3.Connection, found: list[dict], group: str | None,
           limit: int) -> dict:
    if group:
        counts = group_counts(conn, [r["vote_id"] for r in found])
        found = [r for r in found if group in counts.get(r["vote_id"], {})]
    listed = found[:limit]
    if not group:
        counts = group_counts(conn, [r["vote_id"] for r in listed])
    loads = {r["vote_id"]: r for r in conn.execute(
        "SELECT vote_id, counts_match, check_note FROM mp_vote_loads "
        "WHERE vote_id IN (SELECT value FROM json_each(?))",
        (json.dumps([r["vote_id"] for r in listed]),))}
    for r in listed:
        load = loads.get(r["vote_id"])
        by_group = counts.get(r["vote_id"], {})
        r["counts_match"] = load["counts_match"] if load else None
        r["check_note"] = load["check_note"] if load else None
        r["group_counts"] = {group: by_group[group]} if group else by_group
    return {"total": len(found), "returned": len(listed), "items": listed}


def _signed(kind: str, found: list[dict], group: str | None, limit: int) -> dict:
    """Speeches or questions: records that have one group each."""
    col = _GROUP_COLUMN[kind]
    for r in found:
        r["group"] = norm_group(r.pop(col))
    without = sum(r["group"] is None for r in found)
    if group:
        found = [r for r in found if r["group"] == group]
    by_group = Counter(r["group"] for r in found)
    result = {"total": len(found), "returned": min(len(found), limit),
              "by_group": [{"group": g, "count": n} for g, n in by_group.most_common()]}
    if group:
        result["without_group"] = without
    return {**result, "items": found[:limit]}


def coverage(conn: sqlite3.Connection, kinds: tuple[str, ...]) -> dict:
    """The dates each searched table covers, whatever the query, and when it was last loaded."""
    result = {}
    for kind in kinds:
        table, date = _SPECS[kind][:2]
        n, first, last, loaded = conn.execute(
            f"SELECT count(*), min({date}), max({date}), max(loaded_at) FROM {table}").fetchone()
        result[kind] = {"rows": n, "first_date": first, "last_date": last, "loaded_at": loaded}
    return result


def search(conn: sqlite3.Connection, topics: tuple[str, ...] = (), *, any_topic: bool = False,
           matter: str | None = None, since: str | None = None, until: str | None = None,
           group: str | None = None, kinds: tuple[str, ...] = KINDS,
           speech_type: str | None = None, limit: int = DEFAULT_LIMIT, full_text: bool = False,
           db: str | None = None) -> dict:
    """Matches per kind, newest first (raises ``UnknownGroup``). Dates are ISO and inclusive."""
    code = norm_group(group)
    if group is not None and code not in (known := known_groups(conn)):
        raise UnknownGroup(group, known)
    patterns = [topic_pattern(t) for t in topics if t.strip()]
    matter = " ".join(matter.split()) if matter else None
    result = {"_meta": {
        "command": "search", "version": __version__, "db": db,
        "query": {"topics": list(topics), "any": any_topic, "matter": matter, "since": since,
                  "until": until, "group": code, "kinds": list(kinds),
                  "speech_type": speech_type, "limit": limit},
        "coverage": coverage(conn, kinds), "definitions": DEFINITIONS,
        "caller_must": CALLER_MUST}}
    for kind in kinds:
        columns = _SPECS[kind][2]
        found = []
        for row in _candidates(conn, kind, matter, since, until, speech_type):
            matched = matched_columns(row, columns, patterns, any_topic)
            if matched is None:
                continue
            record = {**dict(row), "matched_in": matched}
            if kind == "speeches":
                text = record.pop("text")
                record["text_chars"] = len(text or "")
                record["text" if full_text else "excerpt"] = (
                    text if full_text else excerpt(text, patterns))
            found.append(record)
        result[kind] = (_votes(conn, found, code, limit) if kind == "votes"
                        else _signed(kind, found, code, limit))
    return result
