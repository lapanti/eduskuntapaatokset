"""Plenary roll-call votes from ``SaliDBAanestys`` into ``votes``.

Each vote appears once per language with different ``AanestysId``s; the Finnish row is kept, and
the Swedish one only when a vote has no Finnish row (two such votes 2015–2026).
``IstuntoPvm`` is UTC-shifted on recent rows (a session on 2026-10-02 shows 2026-10-01 21:00), so
``session_date`` comes from the vote's own local start time.

Direction is **not** inferred here. Titles before 2025 read "A / B" without saying which side is
Jaa; only titles that spell out "… JAA / … EI" are parsed, into ``title_*_label``. The sourced
``jaa_label``/``ei_label`` come from the session minutes (``minutes.py``).
"""

from __future__ import annotations

import logging
import re
import sqlite3
from collections.abc import Iterable
from datetime import UTC, datetime

from eduskuntapaatokset.api import BASE_URL, Client
from eduskuntapaatokset.db import upsert

log = logging.getLogger(__name__)

TABLE = "SaliDBAanestys"
SITE = "https://www.eduskunta.fi"
FIRST_YEAR = 2015

_TITLE = re.compile(r"^(?P<jaa>.+?)\s+JAA\s*[/,]\s*(?P<ei>.+?)\s+EI\s*$")


def site_url(path: str | None) -> str | None:
    return f"{SITE}{path}" if path else None


def source_url(vote_id: int) -> str:
    return f"{BASE_URL}/tables/{TABLE}/rows?columnName=AanestysId&columnValue={vote_id}"


def parse_title_labels(title: str | None) -> tuple[str | None, str | None]:
    """``"Mietintö JAA / X:n ehdotus (vl) EI"`` → ``("Mietintö", "X:n ehdotus (vl)")``.

    Returns ``(None, None)`` for titles that do not spell out JAA and EI (all titles before 2025).
    """
    m = _TITLE.match((title or "").strip())
    return (m["jaa"].strip(), m["ei"].strip()) if m else (None, None)


def _int(v) -> int | None:
    return int(v) if v not in (None, "") else None


def vote_row(r: dict, loaded_at: str) -> dict:
    vote_id = int(r["AanestysId"])
    started = r.get("AanestysAlkuaika") or r.get("IstuntoAlkuaika") or None
    jaa_label, ei_label = parse_title_labels(r.get("AanestysOtsikko"))
    return {
        "vote_id": vote_id,
        "language": "fi" if r["KieliId"] == "1" else "sv",
        "session_year": int(r["IstuntoVPVuosi"]),
        "session_number": int(r["IstuntoNumero"]),
        "vote_number": int(r["AanestysNumero"]),
        "session_date": started[:10] if started else None,
        "started_at": started,
        "annulled": 1 if r.get("AanestysMitatoity") == "1" else 0,
        "title": r.get("AanestysOtsikko") or None,
        "item_title": r.get("KohtaOtsikko") or None,
        "item_stage": r.get("KohtaKasittelyVaihe") or None,
        "matter": r.get("AanestysValtiopaivaasia") or None,
        "matter_url": site_url(r.get("AanestysValtiopaivaasiaUrl")),
        "minutes_id": r.get("AanestysPoytakirja") or None,
        "minutes_url": site_url(r.get("AanestysPoytakirjaUrl")),
        "result_url": site_url(r.get("Url")),
        "jaa": _int(r.get("AanestysTulosJaa")),
        "ei": _int(r.get("AanestysTulosEi")),
        "tyhjia": _int(r.get("AanestysTulosTyhjia")),
        "poissa": _int(r.get("AanestysTulosPoissa")),
        "total": _int(r.get("AanestysTulosYhteensa")),
        "title_jaa_label": jaa_label,
        "title_ei_label": ei_label,
        "source_url": source_url(vote_id),
        "loaded_at": loaded_at,
    }


def pick_language(rows: Iterable[dict]) -> list[dict]:
    """One row per (year, session, vote number): Finnish if present, else Swedish."""
    best: dict[tuple, dict] = {}
    for r in rows:
        key = (r["IstuntoVPVuosi"], r["IstuntoNumero"], r["AanestysNumero"])
        if key not in best or (r["KieliId"] == "1" and best[key]["KieliId"] != "1"):
            best[key] = r
    return list(best.values())


def load_votes(client: Client, conn: sqlite3.Connection, *, first_year: int = FIRST_YEAR,
               last_year: int | None = None, minutes_id: str | None = None,
               refresh: bool = False) -> dict:
    """Fetch every vote of session years ``first_year``..``last_year`` and upsert it.

    With *minutes_id* (``"PTK 125/2024 vp"``), fetch only that session's votes instead. Each
    year's rows are drawn until complete (``Client.complete_rows``) and merged before a language
    is picked, so a Finnish row missed by one draw does not leave its Swedish twin in its place.
    ``finnish_only`` counts votes whose Swedish row was never drawn: every vote should exist in
    both languages, so a nonzero count suggests a draw is still short. ``not_converged`` lists
    the filter values whose draws hit the cap.

    Only the columns above are written, so direction columns set by ``minutes.py`` survive a
    reload.
    """
    last_year = last_year or datetime.now(UTC).year
    loaded_at = datetime.now(UTC).isoformat(timespec="seconds")
    filters = ([("AanestysPoytakirja", minutes_id)] if minutes_id else
               [("IstuntoVPVuosi", str(y)) for y in range(first_year, last_year + 1)])
    stats = {"votes": 0, "swedish_only": 0, "finnish_only": 0, "annulled": 0, "title_labels": 0,
             "draws": 0, "conflicts": 0, "foreign": 0, "not_converged": []}
    for column, value in filters:
        drawn = client.complete_rows(TABLE, key="AanestysId", column=column, value=value,
                                     refresh=refresh)
        languages: dict[tuple, set[str]] = {}
        for r in drawn.rows.values():
            key = (r["IstuntoVPVuosi"], r["IstuntoNumero"], r["AanestysNumero"])
            languages.setdefault(key, set()).add(r["KieliId"])
        finnish_only = sum(langs == {"1"} for langs in languages.values())
        stats["finnish_only"] += finnish_only
        stats["draws"] += drawn.draws
        stats["conflicts"] += len(drawn.conflicts)
        stats["foreign"] += len(drawn.foreign)
        if not drawn.converged:
            stats["not_converged"].append(value)
        picked = pick_language(drawn.rows.values())
        for r in picked:
            row = vote_row(r, loaded_at)
            if conn.execute("SELECT 1 FROM votes WHERE session_year = ? AND session_number = ? "
                            "AND vote_number = ? AND source = 'api'",
                            (row["session_year"], row["session_number"],
                             row["vote_number"])).fetchone():
                continue  # loaded from api.eduskunta.fi: never replaced by an avoindata row
            # the same vote may have been stored under its other-language id on an earlier load
            conn.execute("DELETE FROM votes WHERE session_year = ? AND session_number = ? "
                         "AND vote_number = ? AND vote_id != ?",
                         (row["session_year"], row["session_number"], row["vote_number"],
                          row["vote_id"]))
            upsert(conn, "votes", row, "vote_id")
            stats["votes"] += 1
            stats["swedish_only"] += row["language"] == "sv"
            stats["annulled"] += row["annulled"]
            stats["title_labels"] += row["title_jaa_label"] is not None
        conn.commit()
        log.info("votes %s: %d votes from %d rows, %d draws (new per draw %s, stop %s, %d replayed),"
                 " %d Finnish-only, %d conflicts, %d foreign", value, len(picked),
                 len(drawn.rows), drawn.draws, drawn.new_per_draw, drawn.stop, drawn.replayed,
                 finnish_only, len(drawn.conflicts), len(drawn.foreign))
    log.info("votes: %(votes)d, %(swedish_only)d Swedish-only, %(finnish_only)d Finnish-only, "
             "%(annulled)d annulled, %(title_labels)d with JAA/EI in the title, %(draws)d draws, "
             "not converged: %(not_converged)s", stats)
    return stats
