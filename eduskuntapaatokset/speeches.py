"""Plenary speeches (täysistuntopuheenvuorot) from api.eduskunta.fi into ``speeches``.

One dataset job per session year (category ``puheenvuoro``, ``valtiopaivavuosi`` exact), checked
against ``/search/count``; ``puheenvuoroXml`` is excluded (the plain ``puheenvuoro`` text is kept).
Party-group speeches (ryhmäpuheenvuorot, type ``R``) are rows of the same table, also exposed as
the view ``group_speeches``; ``load_speeches(type_code="R")`` fetches only those.

The speaker is ``puhuja.henkilonro`` (= ``members.person_id``); names are kept as given for
auditing only. A speech with no ``henkilonro`` is stored with ``person_id`` NULL and counted, never
matched by name. Times are UTC in the source (``+00:00``); ``session_date`` is the
Europe/Helsinki date of ``aloitushetki``.
"""

from __future__ import annotations

import json
import logging
import sqlite3
from datetime import UTC, datetime
from urllib.parse import quote
from zoneinfo import ZoneInfo

from eduskuntapaatokset.api_votes import fi
from eduskuntapaatokset.db import upsert
from eduskuntapaatokset.eduskunta_api import EduskuntaApi, all_of, exact, stale
from eduskuntapaatokset.votes import FIRST_YEAR, SITE

log = logging.getLogger(__name__)

HELSINKI = ZoneInfo("Europe/Helsinki")
SORT = [{"property": "aloitushetki", "ascending": True}]
FIELDS = {"operation": "exclude", "list": ["puheenvuoroXml"]}


def _int(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def search_url(category: str, ident: str) -> str:
    """A GET URL that returns exactly this object from the search API."""
    q = json.dumps({"category": category, "expression": {"ids": [ident]}}, separators=(",", ":"),
                   ensure_ascii=False)
    return f"https://api.eduskunta.fi/api/v1/search?q={quote(q, safe='')}"


def local_date(ts: str | None) -> str | None:
    if not ts:
        return None
    return datetime.fromisoformat(ts).astimezone(HELSINKI).date().isoformat()


def speech_row(p: dict, loaded_at: str) -> dict:
    puhuja = p.get("puhuja") or {}
    item = fi_obj(p.get("poytakirjanasiankohta"))
    asia = fi_obj(p.get("asia"))
    year, number = _int(p.get("valtiopaivavuosi")), _int(p.get("taysistuntonumero"))
    return {
        "speech_id": p["id"],
        "minutes_id": fi(p.get("tunnus")),
        "session_year": year,
        "session_number": number,
        "item_number": item.get("kohtanumero"),
        "item_title": item.get("nimeketeksti"),
        "matter": asia.get("eduskuntatunnus"),
        "matter_title": asia.get("nimeketeksti"),
        # 4451 speeches of 2015–2026 have a blank (" ") type in the source: stored as NULL
        "type_code": (p.get("puheenvuorotyyppikoodi") or "").strip() or None,
        "type_name": (p.get("puheenvuorotyyppinimi") or "").strip() or None,
        "person_id": _int(puhuja.get("henkilonro")),
        "first_name": puhuja.get("etunimi") or None,
        "last_name": puhuja.get("sukunimi") or None,
        "speaker_role": puhuja.get("asema") or None,
        "speaker_group": puhuja.get("lisatieto") or None,
        "group_ref": puhuja.get("eduskuntaryhma_tunnus") or None,
        "started_at": p.get("aloitushetki"),
        "ended_at": p.get("lopetushetki"),
        "session_date": local_date(p.get("aloitushetki")),
        "status": p.get("tila"),
        "text": p.get("puheenvuoro"),
        "minutes_url": (f"{SITE}/valtiopaivaasiakirjat/PTK+{number}/{year}"
                        if year and number else None),
        "source_url": search_url("puheenvuoro", p["id"]),
        "loaded_at": loaded_at,
    }


def fi_obj(v) -> dict:
    """``{"fi": {...}, "sv": {...}}`` → the Finnish dict (or {})."""
    if isinstance(v, dict):
        return v.get("fi") or {}
    return {}


def load_speeches(api: EduskuntaApi, conn: sqlite3.Connection, *, first_year: int = FIRST_YEAR,
                  last_year: int | None = None, type_code: str | None = None,
                  refresh: bool = False) -> dict:
    """Fetch and upsert speeches of ``first_year``..``last_year`` (only *type_code* if given).

    Commits per year. ``incomplete`` lists years whose dataset did not match its count.
    """
    last_year = last_year or datetime.now(UTC).year
    stats = {"speeches": 0, "no_person": 0, "incomplete": []}
    for year in range(first_year, last_year + 1):
        loaded_at = datetime.now(UTC).isoformat(timespec="seconds")
        expr = all_of(exact("valtiopaivavuosi", str(year)),
                      exact("puheenvuorotyyppikoodi", type_code) if type_code else None)
        ds = api.dataset("puheenvuoro", expr, sort=SORT, fields=FIELDS,
                         refresh=stale(year, refresh))
        if not ds.complete:
            stats["incomplete"].append(f"{year}: {len(ds.rows)} of {ds.expected}, "
                                       f"{ds.duplicates} duplicates")
        for r in ds.rows.values():
            row = speech_row(r["puheenvuoro"], loaded_at)
            upsert(conn, "speeches", row, "speech_id")
            stats["speeches"] += 1
            stats["no_person"] += row["person_id"] is None
        conn.commit()
        log.info("speeches %d%s: %d", year, f" type {type_code}" if type_code else "",
                 len(ds.rows))
    return stats


def speeches_report(conn: sqlite3.Connection) -> dict:
    one = lambda sql: conn.execute(sql).fetchone()[0]
    return {
        "speeches": one("SELECT count(*) FROM speeches"),
        "group_speeches": one("SELECT count(*) FROM group_speeches"),
        "by_type": conn.execute("SELECT type_code, type_name, count(*) FROM speeches "
                                "GROUP BY 1, 2 ORDER BY 3 DESC").fetchall(),
        "by_year": conn.execute("SELECT session_year, count(*), sum(type_code = 'R') "
                                "FROM speeches GROUP BY 1 ORDER BY 1").fetchall(),
        "no_person": one("SELECT count(*) FROM speeches WHERE person_id IS NULL"),
        "speakers": one("SELECT count(DISTINCT person_id) FROM speeches"),
        "speakers_not_in_members": conn.execute(
            "SELECT person_id, min(first_name), min(last_name), min(speaker_role), count(*) "
            "FROM speeches WHERE person_id IS NOT NULL AND person_id NOT IN "
            "(SELECT person_id FROM members) GROUP BY 1 ORDER BY 5 DESC").fetchall(),
        "no_text": one("SELECT count(*) FROM speeches WHERE text IS NULL OR text = ''"),
    }
