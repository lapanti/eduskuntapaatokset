"""MPs from api.eduskunta.fi: the ``kansanedustaja`` dataset into ``members`` + child tables.

One dataset job (sorted by ``henkilonro``), checked against ``/search/count``; a search result's
``kansanedustaja`` object is the same as ``GET /kansanedustajat/{henkilonro}`` (checked
2026-11-26). ``henkilonro`` is ``members.person_id`` (= ``EdustajaHenkiloNumero``).

Columns the new API does not carry, kept from the earlier avoindata ``MemberOfParliament`` load
and never overwritten with NULL: ``sort_name`` (``LajitteluNimi``) and ``person_type``
(``Henkilo/@tyyppiKoodi``). ``death_date`` is a year in both sources (``kuolemavuosi``).

Codes keep the stored form: ``KOK01~KANSALLISEN KOKOOMUKSEN EDUSKUNTARYHMÄ`` → ``kok01``,
``VARS02`` → ``vars02`` (``person.norm_group`` joins on them). A span is current when it has no
end date; ``party`` (English group name) is set for sitting MPs (``edustajantoimenTila`` =
``Nykyinen``) only, as the avoindata ``party`` column was; ``minister`` is
``nykyinenMinisteriys`` being set. Cabinet names arrive upper-case (``VANHANEN II``) and are
stored as before (``Vanhanen II``).
"""

from __future__ import annotations

import logging
import re
import sqlite3
from dataclasses import dataclass, field
from datetime import UTC, datetime

from eduskuntapaatokset.db import insert_many
from eduskuntapaatokset.eduskunta_api import BASE_URL, EduskuntaApi

log = logging.getLogger(__name__)

CATEGORY = "kansanedustaja"
SORT = [{"property": "henkilonro", "ascending": True}]
CHILD_TABLES = ("member_terms", "member_districts", "member_groups", "member_minister_posts")
# not in the new API: an update keeps the stored value
UNSOURCED = ("sort_name", "person_type")
SITTING = "Nykyinen"

_ISO = re.compile(r"^\d{4}(-\d{2}-\d{2})?$")
_ROMAN = re.compile(r"^[IVX]+$")
_PARTICLES = {"VON": "von"}


def source_url(person_id: int) -> str:
    return f"{BASE_URL}/kansanedustajat/{person_id}"


def iso_date(s: str | None) -> str | None:
    """``YYYY-MM-DD`` (or ``YYYY``) as given; empty → None; anything else kept and logged."""
    s = (s or "").strip()
    if not s:
        return None
    if not _ISO.match(s):
        log.warning("unexpected date %r kept verbatim", s)
    return s


def code(tunnus: str | None) -> str | None:
    """``KOK01~KANSALLISEN KOKOOMUKSEN EDUSKUNTARYHMÄ`` → ``kok01``."""
    c = (tunnus or "").split("~", 1)[0].strip().lower()
    return c or None


def cabinet_name(s: str | None) -> str | None:
    """``VANHANEN II`` → ``Vanhanen II``, ``VON FIEANDT`` → ``von Fieandt``."""
    words = (s or "").split()
    if not words:
        return None
    return " ".join(w if _ROMAN.match(w) else _PARTICLES.get(w) or w.capitalize() for w in words)


def _fi(v) -> str | None:
    if isinstance(v, dict):
        v = v.get("fi")
    v = (v or "").strip() if isinstance(v, str) else v
    return v or None


@dataclass
class Member:
    person_id: int
    last_name: str
    first_name: str | None = None
    full_first_names: str | None = None
    birth_year: int | None = None
    birth_place: str | None = None
    death_date: str | None = None
    gender: str | None = None
    home_municipality: str | None = None
    profession: str | None = None
    mp_ended_date: str | None = None
    party: str | None = None
    minister: int = 0
    current_group_code: str | None = None
    current_group_name: str | None = None
    current_district_code: str | None = None
    current_district_name: str | None = None
    terms: list[dict] = field(default_factory=list)
    districts: list[dict] = field(default_factory=list)
    groups: list[dict] = field(default_factory=list)
    minister_posts: list[dict] = field(default_factory=list)


def _span(d: dict) -> dict:
    return {"start_date": iso_date(d.get("alkupvm")), "end_date": iso_date(d.get("loppupvm"))}


def _unit(d: dict) -> dict:
    span = _span(d)
    return {"code": code(d.get("tunnus")), "name": _fi(d.get("nimi")), **span,
            "is_current": int(span["end_date"] is None)}


def parse_kansanedustaja(k: dict) -> Member:
    death = k.get("kuolemavuosi")
    m = Member(
        person_id=int(k["henkilonro"]),
        last_name=(k.get("sukunimi") or "").strip(),
        first_name=_fi(k.get("kutsumanimi")),
        full_first_names=_fi(k.get("etunimet")),
        birth_year=k.get("syntymavuosi"),
        birth_place=_fi(k.get("syntymapaikka")),
        death_date=str(death) if death else None,
        gender=_fi(k.get("sukupuolikoodi")),
        home_municipality=_fi(k.get("kotikunta")),
        profession=_fi(k.get("ammatti")),
        mp_ended_date=iso_date(k.get("kansanedustajuusPaattynytPvm")),
        minister=int(_fi(k.get("nykyinenMinisteriys")) is not None),
    )
    m.terms = [s for s in map(_span, k.get("edustajatoimet") or [])
               if s["start_date"] or s["end_date"]]
    m.districts = [d for d in map(_unit, k.get("vaalipiirit") or []) if d["code"] or d["name"]]
    m.groups = [g for g in map(_unit, k.get("eduskuntaryhmat") or []) if g["code"] or g["name"]]
    cur_d = [d for d in m.districts if d["is_current"]]
    cur_g = [g for g in m.groups if g["is_current"]]
    if len(cur_d) > 1 or len(cur_g) > 1:
        log.warning("henkilonro %s: %d open districts, %d open groups; first kept as current",
                    m.person_id, len(cur_d), len(cur_g))
    if cur_d:
        m.current_district_code, m.current_district_name = cur_d[0]["code"], cur_d[0]["name"]
    if cur_g:
        m.current_group_code, m.current_group_name = cur_g[0]["code"], cur_g[0]["name"]
    if k.get("edustajantoimenTila") == SITTING:
        nimi = (k.get("viimeisinEduskuntaryhma") or {}).get("nimi") or {}
        m.party = (nimi.get("en") or "").strip() or None
    for j in (k.get("valtioneuvostonJasenyydet") or {}).get("fi") or []:
        title = _fi(j.get("nimi"))
        if title or j.get("alkupvm"):
            m.minister_posts.append({"title": title, "cabinet": cabinet_name(j.get("hallitus")),
                                     **_span(j)})
    return m


def store_member(conn: sqlite3.Connection, m: Member, loaded_at: str) -> None:
    """Upsert one member and replace its child rows. Does not commit.

    ``UNSOURCED`` columns are inserted as NULL for a new person and left as stored otherwise.
    """
    row = {
        "person_id": m.person_id, "last_name": m.last_name, "first_name": m.first_name,
        "full_first_names": m.full_first_names, "sort_name": None, "person_type": None,
        "birth_year": m.birth_year, "birth_place": m.birth_place, "death_date": m.death_date,
        "gender": m.gender, "home_municipality": m.home_municipality, "profession": m.profession,
        "mp_ended_date": m.mp_ended_date, "party": m.party, "minister": m.minister,
        "current_group_code": m.current_group_code, "current_group_name": m.current_group_name,
        "current_district_code": m.current_district_code,
        "current_district_name": m.current_district_name,
        "source_url": source_url(m.person_id), "loaded_at": loaded_at,
    }
    cols = list(row)
    updates = ", ".join(f"{c} = excluded.{c}" for c in cols
                        if c != "person_id" and c not in UNSOURCED)
    conn.execute(f"INSERT INTO members ({', '.join(cols)}) "
                 f"VALUES ({', '.join(':' + c for c in cols)}) "
                 f"ON CONFLICT(person_id) DO UPDATE SET {updates}", row)
    stored = [dict(r) for r in conn.execute(
        "SELECT title, cabinet, start_date, end_date FROM member_minister_posts "
        "WHERE person_id = ?", (m.person_id,))]
    posts = [keep_year_precision(p, stored) for p in m.minister_posts]
    for t in CHILD_TABLES:
        conn.execute(f"DELETE FROM {t} WHERE person_id = ?", (m.person_id,))
    pid = {"person_id": m.person_id}
    insert_many(conn, "member_terms", [{**pid, **r} for r in m.terms])
    insert_many(conn, "member_districts", [{**pid, **r} for r in m.districts])
    insert_many(conn, "member_groups", [{**pid, **r} for r in m.groups])
    insert_many(conn, "member_minister_posts", [{**pid, **r} for r in posts])


def keep_year_precision(post: dict, stored: list[dict]) -> dict:
    """Undo the API's widening of a year-only date when the stored row says it was one.

    avoindata gave some early posts as years (``1983``–``1987``); api.eduskunta.fi gives the same
    posts as ``1983-01-01``–``1987-12-31``, a precision nobody recorded. When a stored post with
    the same title and cabinet has exactly those years, its year-only dates are kept. A post
    with no such stored row keeps the API's dates (three posts genuinely run 1 Jan–31 Dec).
    """
    s, e = post["start_date"] or "", post["end_date"] or ""
    for old in stored:
        if (old["title"], old["cabinet"]) != (post["title"], post["cabinet"]):
            continue
        os_, oe = old["start_date"] or "", old["end_date"] or ""
        start_ok = s == os_ or (len(os_) == 4 and s == f"{os_}-01-01")
        end_ok = e == oe or (len(oe) == 4 and e == f"{oe}-12-31")
        if start_ok and end_ok and (len(os_) == 4 or len(oe) == 4):
            return {**post, "start_date": old["start_date"], "end_date": old["end_date"]}
    return post


def load_members(api: EduskuntaApi, conn: sqlite3.Connection, *, refresh: bool = False) -> dict:
    """Fetch every MP and store them. Returns load statistics.

    Stores nothing when the dataset is short, padded or has duplicate ids (``complete`` false):
    a partial roster would silently drop people from every join.
    """
    loaded_at = datetime.now(UTC).isoformat(timespec="seconds")
    ds = api.dataset(CATEGORY, None, sort=SORT, refresh=refresh)
    stats = {"rows": len(ds.rows), "expected": ds.expected, "duplicates": ds.duplicates,
             "stored": 0, "errors": 0, "complete": ds.complete}
    if not ds.complete:
        log.error("members: dataset has %d rows (%d duplicates), count says %d; nothing stored",
                  len(ds.rows), ds.duplicates, ds.expected)
        return stats
    seen: set[int] = set()
    for i, (rid, r) in enumerate(ds.rows.items(), 1):
        try:
            m = parse_kansanedustaja(r["kansanedustaja"])
        except (KeyError, TypeError, ValueError) as e:
            stats["errors"] += 1
            log.warning("kansanedustaja %r: unusable result (%s), skipped", rid, e)
            continue
        if str(m.person_id) != str(rid):
            log.warning("result id %s: henkilonro is %s; using henkilonro", rid, m.person_id)
        if m.person_id in seen:
            stats["errors"] += 1
            log.warning("henkilonro %s: second result (id %s) skipped", m.person_id, rid)
            continue
        seen.add(m.person_id)
        store_member(conn, m, loaded_at)
        stats["stored"] += 1
        if i % 200 == 0:
            conn.commit()
    conn.commit()
    log.info("members: %(stored)d stored of %(rows)d rows (%(expected)d expected), "
             "%(errors)d errors", stats)
    return stats
