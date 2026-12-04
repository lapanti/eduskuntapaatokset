"""Per-MP choices (``SaliDBAanestysEdustaja``) and documents (``SaliDBAanestysAsiakirja``) per vote.

Both tables ignore ``pkStartValue`` and are far too large to page whole, but filter by
``AanestysId``: two pages of MP rows and one of documents per vote, 3 requests, more when the
paging needs refetches or a budget vote lists hundreds of documents (~12 h in all). Only Finnish
votes are crawled; MP rows exist under both language ids.

Nothing is imputed: ``choice`` is ``EdustajaAanestys`` as given, identity is
``EdustajaHenkiloNumero``. Each vote's per-MP counts are checked against its own totals and every
deviation is written to ``mp_vote_loads.check_note``; a source anomaly becomes a note, never an
exception. ``mp_vote_loads`` is also the resume marker: one row per vote fetched and committed.
"""

from __future__ import annotations

import logging
import sqlite3
import time
from collections import Counter
from datetime import UTC, datetime

from eduskuntapaatokset.api import Client
from eduskuntapaatokset.db import insert_many, upsert
from eduskuntapaatokset.votes import site_url

log = logging.getLogger(__name__)

MP_TABLE = "SaliDBAanestysEdustaja"
DOC_TABLE = "SaliDBAanestysAsiakirja"
# EdustajaAanestys value → votes column holding its total
CHOICES = {"Jaa": "jaa", "Ei": "ei", "Tyhjää": "tyhjia", "Poissa": "poissa"}
PROGRESS_EVERY = 100
MAX_CONSECUTIVE_FAILURES = 20
# vote 56880: 119–199 unique rows per draw; the client stops earlier after two fruitless draws
MAX_FETCH_ATTEMPTS = 8


def _int(v) -> int | None:
    return int(v) if v not in (None, "") else None


def mp_vote_row(r: dict) -> dict:
    return {
        "row_id": int(r["EdustajaId"]),
        "vote_id": int(r["AanestysId"]),
        "person_id": _int(r.get("EdustajaHenkiloNumero")),
        "group_code": r.get("EdustajaRyhmaLyhenne") or None,
        "choice": r.get("EdustajaAanestys") or "",
        "first_name": r.get("EdustajaEtunimi") or None,
        "last_name": r.get("EdustajaSukunimi") or None,
    }


def document_row(r: dict) -> dict:
    return {
        "row_id": int(r["AsiakirjaId"]),
        "vote_id": int(r["AanestysId"]),
        "document": r.get("Asiakirja") or "",
        "document_url": site_url(r.get("AsiakirjaUrl")),
    }


def check_counts(vote: sqlite3.Row | dict, mp_rows: list[dict],
                 docs: list[dict]) -> tuple[bool, list[str]]:
    """Do the per-MP choices add up to the vote's totals? Returns (match, notes on every deviation).

    ``match`` covers the four totals only; the notes also flag choices outside the four, rows
    without a person, a person or document listed twice.
    """
    counts = Counter(r["choice"] for r in mp_rows)
    notes = []
    match = True
    for choice, col in CHOICES.items():
        expected = (vote[col] or 0) if col == "tyhjia" else vote[col]
        if counts[choice] != expected:
            match = False
            notes.append(f"{col} rows {counts[choice]} vote {expected}")
    for choice, n in sorted(counts.items()):
        if choice not in CHOICES:
            notes.append(f"unknown_choice {choice!r}×{n}")
    missing = sum(r["person_id"] is None for r in mp_rows)
    if missing:
        notes.append(f"missing_person_id {missing}")
    twice = sorted(p for p, n in Counter(r["person_id"] for r in mp_rows
                                         if r["person_id"] is not None).items() if n > 1)
    if twice:
        notes.append("duplicate_person_id " + ",".join(map(str, twice)))
    docs_twice = sorted(d for d, n in Counter(r["document"] for r in docs).items() if n > 1)
    if docs_twice:
        notes.append("duplicate_document " + ",".join(docs_twice))
    return match, notes


def fetch_vote(client: Client, vote: sqlite3.Row | dict, *,
               refresh: bool = False) -> tuple[list[dict], list[dict], dict]:
    """MP rows, document rows and the ``mp_vote_loads`` row for one vote. Does not write.

    Offset pages of a filtered table are not stably ordered (see ``Client.complete_rows``;
    vote 56880: 184 of 199 unique on one fetch). MP rows are drawn until there are
    ``votes.total`` of them, two draws in a row add nothing new, or ``MAX_FETCH_ATTEMPTS`` is
    reached; a shortfall then shows up in the count check. Every draw has its own URL, so a rerun
    from the cache reads draw 1 locally and refetches the rest.
    """
    vote_id = vote["vote_id"]
    by_vote = {"column": "AanestysId", "value": str(vote_id), "refresh": refresh}
    mp = client.complete_rows(MP_TABLE, key="EdustajaId", target=vote["total"],
                              max_draws=MAX_FETCH_ATTEMPTS if vote["total"] is not None else 1,
                              **by_vote)
    # documents have no total to draw towards: one draw, and one more when it spanned pages
    docs = client.complete_rows(DOC_TABLE, key="AsiakirjaId", max_draws=1, **by_vote)
    notes = []
    if docs.pages > 1:
        docs.add(client.draw(DOC_TABLE, 2, key="AsiakirjaId", **by_vote)[0])
        notes.append("documents_paged")
    if mp.foreign or docs.foreign:
        notes.append(f"foreign_rows {len(mp.foreign) + len(docs.foreign)}")
    if mp.conflicts or docs.conflicts:
        notes.append(f"conflicting_row {len(mp.conflicts) + len(docs.conflicts)}")
    mp_rows = [mp_vote_row(r) for r in mp.rows.values()]
    doc_rows = [document_row(r) for r in docs.rows.values()]
    match, check = check_counts(vote, mp_rows, doc_rows)
    load = {"vote_id": vote_id, "mp_rows": len(mp_rows), "document_rows": len(doc_rows),
            "fetch_attempts": mp.draws, "counts_match": int(match),
            "check_note": "; ".join(check + notes) or None}
    return mp_rows, doc_rows, load


def store_vote(conn: sqlite3.Connection, mp_rows: list[dict], docs: list[dict], load: dict,
               loaded_at: str) -> None:
    """Replace one vote's rows and mark it loaded. Does not commit."""
    conn.execute("DELETE FROM mp_votes WHERE vote_id = ?", (load["vote_id"],))
    conn.execute("DELETE FROM vote_documents WHERE vote_id = ?", (load["vote_id"],))
    insert_many(conn, "mp_votes", mp_rows)
    insert_many(conn, "vote_documents", docs)
    upsert(conn, "mp_vote_loads", {**load, "loaded_at": loaded_at}, "vote_id")


def pending_votes(conn: sqlite3.Connection, vote_ids: list[int] | None = None) -> list[sqlite3.Row]:
    """Finnish votes not yet in ``mp_vote_loads``, or exactly *vote_ids* (loaded or not)."""
    if vote_ids:
        marks = ",".join("?" * len(vote_ids))
        return conn.execute(f"SELECT * FROM votes WHERE vote_id IN ({marks}) ORDER BY vote_id",
                            vote_ids).fetchall()
    return conn.execute("SELECT * FROM votes WHERE language = 'fi' AND vote_id NOT IN "
                        "(SELECT vote_id FROM mp_vote_loads) ORDER BY vote_id").fetchall()


def load_mp_votes(client: Client, conn: sqlite3.Connection, *, vote_ids: list[int] | None = None,
                  limit: int | None = None, refresh: bool = False) -> dict:
    """Fetch and store MP rows and documents for every pending vote, committing per vote.

    A vote that still fails after the client's retries is rolled back, logged and left unmarked,
    so a rerun tries it again. Stops after ``MAX_CONSECUTIVE_FAILURES`` failures in a row (the
    API is down; rerun later).
    """
    votes = pending_votes(conn, vote_ids)
    if vote_ids and len(votes) < len(set(vote_ids)):
        missing = sorted(set(vote_ids) - {v["vote_id"] for v in votes})
        log.warning("not in votes, skipped: %s", missing)
    if limit is not None:
        votes = votes[:limit]
    stats = {"votes": 0, "mp_rows": 0, "documents": 0, "refetched": 0, "mismatches": 0,
             "noted": 0, "failed": []}
    started = time.monotonic()
    consecutive = 0
    for i, vote in enumerate(votes, 1):
        loaded_at = datetime.now(UTC).isoformat(timespec="seconds")
        try:
            mp_rows, docs, load = fetch_vote(client, vote, refresh=refresh)
            store_vote(conn, mp_rows, docs, load, loaded_at)
            conn.commit()
        except Exception as exc:  # noqa: BLE001 — one bad vote must not stop a 5-hour crawl
            conn.rollback()
            log.error("vote %d failed: %r", vote["vote_id"], exc)
            stats["failed"].append(vote["vote_id"])
            consecutive += 1
            if consecutive >= MAX_CONSECUTIVE_FAILURES:
                log.error("%d failures in a row, stopping", consecutive)
                break
            continue
        consecutive = 0
        stats["votes"] += 1
        stats["mp_rows"] += load["mp_rows"]
        stats["documents"] += load["document_rows"]
        stats["refetched"] += load["fetch_attempts"] > 1
        stats["mismatches"] += not load["counts_match"]
        stats["noted"] += load["check_note"] is not None
        if not load["counts_match"]:
            log.warning("vote %d: %s", vote["vote_id"], load["check_note"])
        if i % PROGRESS_EVERY == 0 or i == len(votes):
            rate = i / max(time.monotonic() - started, 1e-9)
            eta = (len(votes) - i) / rate if rate else 0
            log.info("progress %d/%d votes, %.2f votes/s, ETA %dh%02dm, %d refetched, "
                     "%d mismatches, %d failed", i, len(votes), rate, eta // 3600,
                     eta % 3600 // 60, stats["refetched"], stats["mismatches"],
                     len(stats["failed"]))
    return stats


def mp_votes_report(conn: sqlite3.Connection) -> dict:
    """State of the whole database, not just the last run: coverage and every anomaly."""
    def one(sql: str):
        return conn.execute(sql).fetchone()[0]

    return {
        "fi_votes": one("SELECT count(*) FROM votes WHERE language = 'fi'"),
        "loaded": one("SELECT count(*) FROM mp_vote_loads"),
        "remaining": one("SELECT count(*) FROM votes WHERE language = 'fi' AND vote_id NOT IN "
                         "(SELECT vote_id FROM mp_vote_loads)"),
        "not_finnish": one("SELECT count(*) FROM votes WHERE language != 'fi'"),
        "mp_rows": one("SELECT count(*) FROM mp_votes"),
        "documents": one("SELECT count(*) FROM vote_documents"),
        "refetched": one("SELECT count(*) FROM mp_vote_loads WHERE fetch_attempts > 1"),
        "no_documents": one("SELECT count(*) FROM mp_vote_loads WHERE document_rows = 0"),
        "mismatches": conn.execute(
            "SELECT l.vote_id, l.check_note, v.result_url FROM mp_vote_loads l "
            "JOIN votes v USING (vote_id) WHERE l.counts_match = 0 ORDER BY l.vote_id").fetchall(),
        "noted": conn.execute(
            "SELECT vote_id, check_note FROM mp_vote_loads WHERE counts_match = 1 "
            "AND check_note IS NOT NULL AND check_note != 'documents_paged' "  # bookkeeping only
            "ORDER BY vote_id").fetchall(),
        "unknown_persons": conn.execute(
            "SELECT person_id, min(first_name), min(last_name), count(DISTINCT vote_id) "
            "FROM mp_votes WHERE person_id IS NOT NULL "
            "AND person_id NOT IN (SELECT person_id FROM members) "
            "GROUP BY person_id ORDER BY person_id").fetchall(),
        "missing_person_rows": one("SELECT count(*) FROM mp_votes WHERE person_id IS NULL"),
    }
