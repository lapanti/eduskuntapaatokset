"""Written questions (kirjalliset kysymykset, KK) from api.eduskunta.fi into ``written_questions``.

One dataset job per year (category ``valtiopaivaasia``, ``asiakirjatyyppikoodi = KK`` and
``valtiopaivavuosi`` exact), checked against ``/search/count``.

The asker is the first signer, ``ensimmainenAllekirjoittaja[].henkilonro`` (= ``members.person_id``).
The matter record gives co-signers only as a count (``muidenAllekirjoittajienLkm``), not who they
are: ``other_signers`` is that count, and no co-signer is attributed to anyone here. The answer,
when there is one, is the ``KKV`` document among ``kasittelynAsiakirjat``; the minister who
answered is the ``Vastannut ministeri`` of ``kasittelyt`` (a person id, which need not be an MP).
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime
from urllib.parse import quote

from eduskuntapaatokset.api_votes import fi, matter_url
from eduskuntapaatokset.db import upsert
from eduskuntapaatokset.eduskunta_api import BASE_URL, EduskuntaApi, all_of, exact, stale
from eduskuntapaatokset.votes import FIRST_YEAR

log = logging.getLogger(__name__)

SORT = [{"property": "laadintapvm", "ascending": True}]


def _int(v) -> int | None:
    try:
        return int(v)
    except (TypeError, ValueError):
        return None


def fi_list(v) -> list:
    if isinstance(v, dict):
        return v.get("fi") or []
    return v or []


def question_row(m: dict, loaded_at: str) -> dict:
    ident = fi(m.get("eduskuntatunnus")) or m.get("id")
    signers = fi_list(m.get("ensimmainenAllekirjoittaja"))
    first = signers[0] if signers else {}
    docs = [d for group in fi_list(m.get("kasittelynAsiakirjat")) for d in group]
    answer = next((d for d in docs if d.get("asiakirjatyyppikoodi") == "KKV"), None)
    minister = next(((t.get("henkilo") or {}) for k in fi_list(m.get("kasittelyt"))
                     for t in k.get("toimenpideToimijat") or []
                     if t.get("rooli") == "Vastannut ministeri"), {})
    return {
        "question_id": ident,
        "year": _int(fi(m.get("valtiopaivavuosi"))),
        "number": m.get("jarjestysnumero"),
        "title": fi(m.get("nimeke")),
        "submitted_date": fi(m.get("laadintapvm")),
        "ended_date": fi(m.get("paattymispvm")),
        "status": fi(m.get("tila")),
        "latest_stage": fi(m.get("viimeisinKasittelyvaihe")),
        "electoral_term": fi(m.get("vaalikausitunnus")),
        "person_id": _int(first.get("henkilonro")),
        "first_name": first.get("etunimi") or None,
        "last_name": first.get("sukunimi") or None,
        "group_code": first.get("eduskuntaryhma") or None,
        "first_signers": len(signers),
        "other_signers": _int(fi(m.get("muidenAllekirjoittajienLkm"))),
        "answer_id": answer.get("eduskuntatunnus") if answer else None,
        "answer_date": answer.get("laadintapvm") if answer else None,
        "answered_by": _int(minister.get("henkilonro")),
        "answered_by_title": minister.get("asema") or None,
        "matter_url": matter_url(ident),
        "source_url": f"{BASE_URL}/valtiopaivaasiat/{quote(ident, safe='')}",
        "loaded_at": loaded_at,
    }


def load_questions(api: EduskuntaApi, conn: sqlite3.Connection, *, first_year: int = FIRST_YEAR,
                   last_year: int | None = None, refresh: bool = False) -> dict:
    last_year = last_year or datetime.now(UTC).year
    stats = {"questions": 0, "no_person": 0, "several_first_signers": 0, "answered": 0,
             "incomplete": []}
    for year in range(first_year, last_year + 1):
        loaded_at = datetime.now(UTC).isoformat(timespec="seconds")
        expr = all_of(exact("asiakirjatyyppikoodi", "KK"), exact("valtiopaivavuosi", str(year)))
        ds = api.dataset("valtiopaivaasia", expr, sort=SORT, refresh=stale(year, refresh))
        if not ds.complete:
            stats["incomplete"].append(f"{year}: {len(ds.rows)} of {ds.expected}, "
                                       f"{ds.duplicates} duplicates")
        for r in ds.rows.values():
            row = question_row(r["valtiopaivaasia"], loaded_at)
            upsert(conn, "written_questions", row, "question_id")
            stats["questions"] += 1
            stats["no_person"] += row["person_id"] is None
            stats["several_first_signers"] += row["first_signers"] > 1
            stats["answered"] += row["answer_id"] is not None
        conn.commit()
        log.info("questions %d: %d", year, len(ds.rows))
    return stats


def questions_report(conn: sqlite3.Connection) -> dict:
    one = lambda sql: conn.execute(sql).fetchone()[0]
    return {
        "questions": one("SELECT count(*) FROM written_questions"),
        "by_year": conn.execute("SELECT year, count(*), count(answer_id) FROM written_questions "
                                "GROUP BY 1 ORDER BY 1").fetchall(),
        "no_person": one("SELECT count(*) FROM written_questions WHERE person_id IS NULL"),
        "several_first_signers": one("SELECT count(*) FROM written_questions "
                                     "WHERE first_signers > 1"),
        "with_other_signers": one("SELECT count(*) FROM written_questions "
                                  "WHERE other_signers > 0"),
        "askers": one("SELECT count(DISTINCT person_id) FROM written_questions"),
        "askers_not_in_members": conn.execute(
            "SELECT person_id, min(first_name), min(last_name), count(*) FROM written_questions "
            "WHERE person_id IS NOT NULL AND person_id NOT IN (SELECT person_id FROM members) "
            "GROUP BY 1 ORDER BY 4 DESC").fetchall(),
    }
