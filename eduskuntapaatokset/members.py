"""MPs from ``MemberOfParliament``: parse the ``<Henkilo>`` XML into ``members`` + child tables.

The XML template is filled with empty shells (``<NykyinenVaalipiiri><Nimi/><AlkuPvm/>…``,
``<ValtioneuvostonJasenyydet><Jasenyys><Ministeriys/>…``) for anyone without that data; such
elements are skipped, never stored as all-NULL rows. Tag names repeat across sections
(``Eduskuntaryhma``, ``Jasenyys``, ``Nimi``), so every lookup uses an explicit path of direct
children — never ``iter()`` or ``.//``.
"""

from __future__ import annotations

import logging
import re
import sqlite3
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, datetime

from eduskuntapaatokset.api import BASE_URL, Client
from eduskuntapaatokset.db import insert_many, upsert

log = logging.getLogger(__name__)

TABLE = "MemberOfParliament"
CHILD_TABLES = ("member_terms", "member_districts", "member_groups", "member_minister_posts")

_DMY = re.compile(r"^(\d{1,2})\.(\d{1,2})\.(\d{4})$")
_YEAR = re.compile(r"^\d{4}$")


def source_url(person_id: int) -> str:
    return f"{BASE_URL}/tables/{TABLE}/rows?columnName=personId&columnValue={person_id}"


def parse_date(s: str | None) -> str | None:
    """``dd.mm.yyyy`` → ``YYYY-MM-DD``; bare year stays ``YYYY``; empty → None.

    Anything else is kept verbatim (and logged) rather than dropped.
    """
    s = (s or "").strip()
    if not s:
        return None
    if m := _DMY.match(s):
        d, mo, y = m.groups()
        return f"{y}-{int(mo):02d}-{int(d):02d}"
    if _YEAR.match(s):
        return s
    log.warning("unparsed date %r kept verbatim", s)
    return s


def _text(el: ET.Element | None, path: str) -> str | None:
    if el is None:
        return None
    t = el.findtext(path)
    t = t.strip() if t else ""
    return t or None


def _children(el: ET.Element | None, path: str) -> list[ET.Element]:
    return [] if el is None else el.findall(path)


@dataclass
class Member:
    person_id: int
    last_name: str
    first_name: str | None = None
    full_first_names: str | None = None
    sort_name: str | None = None
    person_type: str | None = None
    birth_year: int | None = None
    birth_place: str | None = None
    death_date: str | None = None
    gender: str | None = None
    home_municipality: str | None = None
    profession: str | None = None
    mp_ended_date: str | None = None
    current_group_code: str | None = None
    current_group_name: str | None = None
    current_district_code: str | None = None
    current_district_name: str | None = None
    terms: list[dict] = field(default_factory=list)
    districts: list[dict] = field(default_factory=list)
    groups: list[dict] = field(default_factory=list)
    minister_posts: list[dict] = field(default_factory=list)


def _span(el: ET.Element) -> dict:
    return {"start_date": parse_date(_text(el, "AlkuPvm")),
            "end_date": parse_date(_text(el, "LoppuPvm"))}


def parse_henkilo(xml: str) -> Member:
    root = ET.fromstring(xml)
    birth = _text(root, "SyntymaPvm")
    m = Member(
        person_id=int(_text(root, "HenkiloNro")),
        last_name=_text(root, "SukuNimi") or "",
        first_name=_text(root, "KutsumaNimi"),
        full_first_names=_text(root, "EtunimetNimi"),
        sort_name=_text(root, "LajitteluNimi"),
        person_type=(root.get("tyyppiKoodi") or "").strip() or None,
        birth_year=int(birth[-4:]) if birth and birth[-4:].isdigit() else None,
        birth_place=_text(root, "SyntymaPaikka"),
        death_date=parse_date(_text(root, "KuolemaPvm")),
        gender=_text(root, "SukuPuoliKoodi"),
        home_municipality=_text(root, "NykyinenKotikunta"),
        profession=_text(root, "Ammatti"),
        mp_ended_date=parse_date(_text(root, "KansanedustajuusPaattynytPvm")),
    )

    for t in _children(root, "Edustajatoimet/Edustajatoimi"):
        span = _span(t)
        if span["start_date"] or span["end_date"]:
            m.terms.append(span)

    vp = root.find("Vaalipiirit")
    cur = vp.find("NykyinenVaalipiiri") if vp is not None else None
    if cur is not None and (_text(cur, "Tunnus") or _text(cur, "Nimi")):
        m.current_district_code = _text(cur, "Tunnus")
        m.current_district_name = _text(cur, "Nimi")
        m.districts.append({"code": m.current_district_code, "name": m.current_district_name,
                            "start_date": parse_date(_text(cur, "AlkuPvm")), "end_date": None,
                            "is_current": 1})
    for d in _children(vp, "EdellisetVaalipiirit/VaaliPiiri"):
        if _text(d, "Tunnus") or _text(d, "Nimi"):
            m.districts.append({"code": _text(d, "Tunnus"), "name": _text(d, "Nimi"),
                                **_span(d), "is_current": 0})

    er = root.find("Eduskuntaryhmat")
    cur = er.find("NykyinenEduskuntaryhma") if er is not None else None
    if cur is not None and (_text(cur, "Tunnus") or _text(cur, "Nimi")):
        m.current_group_code = _text(cur, "Tunnus")
        m.current_group_name = _text(cur, "Nimi")
        m.groups.append({"code": m.current_group_code, "name": m.current_group_name,
                         "start_date": parse_date(_text(cur, "AlkuPvm")), "end_date": None,
                         "is_current": 1})
    for g in _children(er, "EdellisetEduskuntaryhmat/Eduskuntaryhma"):
        code, name = _text(g, "Tunnus"), _text(g, "Nimi")
        if not (code or name):
            continue
        spans = [s for s in map(_span, g.findall("Jasenyys")) if s["start_date"] or s["end_date"]]
        for s in spans or [{"start_date": None, "end_date": None}]:
            m.groups.append({"code": code, "name": name, **s, "is_current": 0})

    for j in _children(root, "ValtioneuvostonJasenyydet/Jasenyys"):
        title = _text(j, "Nimi")
        if title or _text(j, "AlkuPvm"):
            m.minister_posts.append({"title": title, "cabinet": _text(j, "Hallitus"), **_span(j)})
    return m


def store_member(conn: sqlite3.Connection, m: Member, row: dict, loaded_at: str) -> None:
    """Upsert one member and replace its child rows. Does not commit."""
    upsert(conn, "members", {
        "person_id": m.person_id,
        "last_name": m.last_name or (row.get("lastname") or "").strip(),
        "first_name": m.first_name or (row.get("firstname") or "").strip() or None,
        "full_first_names": m.full_first_names,
        "sort_name": m.sort_name,
        "person_type": m.person_type,
        "birth_year": m.birth_year,
        "birth_place": m.birth_place,
        "death_date": m.death_date,
        "gender": m.gender,
        "home_municipality": m.home_municipality,
        "profession": m.profession,
        "mp_ended_date": m.mp_ended_date,
        "party": (row.get("party") or "").strip() or None,
        "minister": 1 if (row.get("minister") or "").strip() == "t" else 0,
        "current_group_code": m.current_group_code,
        "current_group_name": m.current_group_name,
        "current_district_code": m.current_district_code,
        "current_district_name": m.current_district_name,
        "source_url": source_url(m.person_id),
        "loaded_at": loaded_at,
    }, "person_id")
    for t in CHILD_TABLES:
        conn.execute(f"DELETE FROM {t} WHERE person_id = ?", (m.person_id,))
    pid = {"person_id": m.person_id}
    insert_many(conn, "member_terms", [{**pid, **r} for r in m.terms])
    insert_many(conn, "member_districts", [{**pid, **r} for r in m.districts])
    insert_many(conn, "member_groups", [{**pid, **r} for r in m.groups])
    insert_many(conn, "member_minister_posts", [{**pid, **r} for r in m.minister_posts])


def load_members(client: Client, conn: sqlite3.Connection, *, refresh: bool = False) -> dict:
    """Draw ``MemberOfParliament`` until complete and store every MP. Returns load statistics.

    ``pkStartValue`` is ignored by this table (observed 2026-10-06), so paging is by page offset,
    and offset pages are a random selection: the table is drawn repeatedly and merged by
    ``personId`` (``Client.complete_rows``). ``rows`` is the merged count, ``converged`` false
    when the draw cap was hit.
    """
    loaded_at = datetime.now(UTC).isoformat(timespec="seconds")
    drawn = client.complete_rows(TABLE, key="personId", refresh=refresh)
    log.info("members: %d rows from %d draws (new per draw %s, stop %s, %d replayed), "
             "conflicts (latest draw kept): %s", len(drawn.rows), drawn.draws, drawn.new_per_draw,
             drawn.stop, drawn.replayed, sorted(drawn.conflicts))
    seen: set[int] = set()
    errors = 0
    for i, row in enumerate(drawn.rows.values(), 1):
        try:
            api_id = int(row["personId"])
            m = parse_henkilo(row["XmlDataFi"])
        except (ET.ParseError, KeyError, TypeError, ValueError) as e:
            errors += 1
            log.warning("personId %r: unusable row (%s), skipped", row.get("personId"), e)
            continue
        if m.person_id != api_id:
            log.warning("personId %s: XML HenkiloNro is %s; using personId", api_id, m.person_id)
            m.person_id = api_id
        store_member(conn, m, row, loaded_at)
        seen.add(m.person_id)
        if i % 100 == 0:
            conn.commit()
    conn.commit()
    stats = {"rows": len(drawn.rows), "distinct": len(seen), "errors": errors,
             "draws": drawn.draws, "conflicts": len(drawn.conflicts),
             "converged": drawn.converged}
    log.info("members: %(rows)d rows, %(distinct)d distinct person_id, %(errors)d errors", stats)
    if not drawn.converged:
        log.warning("members: draw cap hit before two fruitless draws; the table may be short")
    return stats
