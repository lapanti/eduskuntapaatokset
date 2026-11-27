"""Roll-call votes, per-MP choices and tallies from ``api.eduskunta.fi`` into the existing tables.

One dataset job per session year (category ``aanestys``, ``istuntovpvuosi`` exact), checked
against ``/search/count``. Each result is one vote with its MP rows (``aanestystapahtumat``) and
tallies by group, government/opposition and district (``*Jakaumat``).

**Identity.** A vote's natural key is (session year, session number, vote number); the API's id is
the same key as text, ``"2026-94-5"``, stored in ``votes.vote_key``. The API has no
``AanestysId``, so:

- a vote already stored from avoindata keeps its ``vote_id`` and every column; only ``vote_key``
  and its ``vote_tallies`` are added. Its MP rows stay the avoindata ones, unless avoindata gave
  none (the 2 Swedish-only votes), in which case the API's MP rows are stored, marked
  ``mp_vote_loads.source = 'api'``. Differences between the two sources are reported by
  ``reconcile.py``, never silently overwritten;
- a vote not in avoindata gets ``vote_id = year·10⁶ + session·10³ + number`` (``2026094005``),
  deterministic and far above any ``AanestysId`` (< 10⁵), with ``source = 'api'``.

MP identity is ``henkilonumero`` (= ``EdustajaHenkiloNumero`` = ``members.person_id``; all 199 of
vote 2026-94-5 match, with identical choices and group codes, checked 2026-11-26). ``choice`` is
``kayttaytyminen.fi`` as given. Nothing is imputed; counts are checked as for avoindata.
"""

from __future__ import annotations

import logging
import sqlite3
from datetime import UTC, datetime

from eduskuntapaatokset.db import insert_many, upsert
from eduskuntapaatokset.eduskunta_api import EduskuntaApi, exact, stale
from eduskuntapaatokset.mp_votes import check_counts
from eduskuntapaatokset.votes import FIRST_YEAR, SITE, parse_title_labels

log = logging.getLogger(__name__)

SORT = [{"property": "aanestysalkuaika", "ascending": True}]
TALLY_KINDS = {"eduskuntaryhmaJakaumat": "group", "hallitusoppositioJakaumat": "government",
               "vaalipiiriJakaumat": "district"}


def fi(v) -> str | None:
    """The Finnish value of a ``{"fi": …, "sv": …}`` field (or the value itself)."""
    if isinstance(v, dict):
        v = v.get("fi")
    if isinstance(v, str):
        v = v.strip()
    return v or None


def natural_key(a: dict) -> tuple[int, int, int]:
    return int(a["istuntovpvuosi"]), int(a["istuntonumero"]), int(a["aanestysnumero"])


def derived_vote_id(year: int, session: int, number: int) -> int:
    assert session < 1000 and number < 1000
    return year * 1_000_000 + session * 1000 + number


def matter_url(matter: str | None) -> str | None:
    """``"HE 132/2026 vp"`` → ``https://www.eduskunta.fi/valtiopaivaasiat/HE+132/2026``."""
    if not matter:
        return None
    ident = matter.removesuffix(" vp").removesuffix(" rd").strip()
    return f"{SITE}/valtiopaivaasiat/{ident.replace(' ', '+')}"


def vote_url(vote_key: str) -> str:
    return f"https://api.eduskunta.fi/api/v1/taysistunnot/aanestykset/{vote_key}"


def vote_row(a: dict, vote_id: int, loaded_at: str) -> dict:
    year, session, number = natural_key(a)
    started = a.get("aanestysalkuaika") or a.get("istuntoalkuaika")
    title = fi(a.get("aanestysotsikko"))
    jaa_label, ei_label = parse_title_labels(title)
    kohta = a.get("kohta") or {}
    matter = fi((kohta.get("asiakirjat") or {}).get("paaasiakirjaEduskuntatunnus"))
    result = a.get("aanestystulos") or {}
    return {
        "vote_id": vote_id,
        "vote_key": a["id"],
        "source": "api",
        "language": "fi",
        "session_year": year,
        "session_number": session,
        "vote_number": number,
        "session_date": started[:10] if started else None,  # local: the API gives +02/+03:00
        "started_at": started,
        "annulled": int(bool(a.get("aanestysmitatoity"))),
        "title": title,
        "item_title": fi(kohta.get("otsikko")),
        "item_stage": fi(kohta.get("kasittelyvaihenimi")),
        "matter": matter,
        "matter_url": matter_url(matter),
        "minutes_id": f"PTK {session}/{year} vp",
        "minutes_url": f"{SITE}/valtiopaivaasiakirjat/PTK+{session}/{year}",
        "result_url": f"{SITE}/aanestystulos/{number}/{session}/{year}",
        "jaa": result.get("jaa"),
        "ei": result.get("ei"),
        "tyhjia": result.get("tyhjia"),
        "poissa": result.get("poissa"),
        "total": result.get("yhteensa"),
        "title_jaa_label": jaa_label,
        "title_ei_label": ei_label,
        "source_url": vote_url(a["id"]),
        "loaded_at": loaded_at,
    }


def mp_rows(a: dict, vote_id: int) -> list[dict]:
    out = []
    for e in a.get("aanestystapahtumat") or []:
        pid = e.get("henkilonumero")
        out.append({
            "vote_id": vote_id,
            "person_id": int(pid) if pid not in (None, "") else None,
            "group_code": fi(e.get("edkryhmalyhenne")),
            "choice": fi(e.get("kayttaytyminen")) or "",
            "first_name": e.get("etunimi") or None,
            "last_name": e.get("sukunimi") or None,
        })
    return out


def tally_rows(a: dict, vote_id: int) -> list[dict]:
    out = []
    for field_name, kind in TALLY_KINDS.items():
        for i, t in enumerate(a.get(field_name) or []):
            out.append({"vote_id": vote_id, "kind": kind, "position": i,
                        "name": fi(t.get("nimi")) or "",
                        "jaa": t.get("jaa"), "ei": t.get("ei"), "tyhjia": t.get("tyhjia"),
                        "poissa": t.get("poissa"), "total": t.get("yhteensa")})
    return out


def store_api_vote(conn: sqlite3.Connection, a: dict, loaded_at: str) -> str:
    """Store one API vote by the rules in the module docstring. Returns what was done:
    ``kept`` (avoindata row kept), ``filled`` (avoindata row kept, MP rows added from the API),
    ``new`` or ``updated`` (an API-sourced row). Does not commit."""
    year, session, number = natural_key(a)
    old = conn.execute("SELECT vote_id, source FROM votes WHERE session_year = ? AND "
                       "session_number = ? AND vote_number = ?", (year, session, number)
                       ).fetchone()
    if old is not None and old["source"] == "avoindata":
        vote_id = old["vote_id"]
        conn.execute("UPDATE votes SET vote_key = ? WHERE vote_id = ?", (a["id"], vote_id))
        action = "kept"
        crawled = conn.execute("SELECT 1 FROM mp_vote_loads WHERE vote_id = ?",
                               (vote_id,)).fetchone()
        if crawled is None and a.get("aanestystapahtumat"):
            vote = conn.execute("SELECT * FROM votes WHERE vote_id = ?", (vote_id,)).fetchone()
            _store_mp_rows(conn, vote, mp_rows(a, vote_id), loaded_at,
                           note="mp_rows_from_api")
            action = "filled"
        _flag_differences(conn, vote_id, a)
    else:
        vote_id = old["vote_id"] if old is not None else derived_vote_id(year, session, number)
        row = vote_row(a, vote_id, loaded_at)
        upsert(conn, "votes", row, "vote_id")  # direction columns are not in row: they survive
        _store_mp_rows(conn, row, mp_rows(a, vote_id), loaded_at)
        action = "updated" if old is not None else "new"
    conn.execute("DELETE FROM vote_tallies WHERE vote_id = ?", (vote_id,))
    insert_many(conn, "vote_tallies", tally_rows(a, vote_id))
    return action


API_DIFFERS = "api_differs:"


def api_differences(vote, stored_mp: list, a: dict) -> list[str]:
    """Where an avoindata vote and its MP rows disagree with the API's version of the vote."""
    new = vote_row(a, vote["vote_id"], "")
    out = []
    if bool(vote["annulled"]) != bool(new["annulled"]):
        out.append(f"annulled {vote['annulled']}→{new['annulled']}")
    for c in ("jaa", "ei", "tyhjia", "poissa", "total"):
        if (vote[c] or 0) != (new[c] or 0):
            out.append(f"{c} {vote[c]}→{new[c]}")
    if stored_mp:
        o = {r["person_id"]: r["choice"] for r in stored_mp}
        n = {r["person_id"]: r["choice"] for r in mp_rows(a, vote["vote_id"])}
        out += [f"person {p} {o.get(p)}→{n.get(p)}" for p in sorted(o.keys() | n.keys(), key=str)
                if o.get(p) != n.get(p)]
    return out


def _flag_differences(conn: sqlite3.Connection, vote_id: int, a: dict) -> None:
    """Append ``api_differs: …`` to the vote's ``mp_vote_loads.check_note`` (replacing an
    earlier one), so a disputed avoindata value is marked in the database, not only in a doc.
    The avoindata values themselves are not changed."""
    load = conn.execute("SELECT check_note FROM mp_vote_loads WHERE vote_id = ?",
                        (vote_id,)).fetchone()
    if load is None:
        return
    vote = conn.execute("SELECT * FROM votes WHERE vote_id = ?", (vote_id,)).fetchone()
    stored = conn.execute("SELECT person_id, choice FROM mp_votes WHERE vote_id = ?",
                          (vote_id,)).fetchall()
    notes = [n for n in (load["check_note"] or "").split("; ")
             if n and not n.startswith(API_DIFFERS)]
    diffs = api_differences(vote, stored, a)
    if diffs:
        notes.append(f"{API_DIFFERS} " + ", ".join(diffs))
    conn.execute("UPDATE mp_vote_loads SET check_note = ? WHERE vote_id = ?",
                 ("; ".join(notes) or None, vote_id))


def _store_mp_rows(conn: sqlite3.Connection, vote, rows: list[dict], loaded_at: str,
                   note: str | None = None) -> None:
    match, notes = check_counts(vote, rows, [])
    if note:
        notes.append(note)
    conn.execute("DELETE FROM mp_votes WHERE vote_id = ?", (vote["vote_id"],))
    insert_many(conn, "mp_votes", rows)
    upsert(conn, "mp_vote_loads", {
        "vote_id": vote["vote_id"], "mp_rows": len(rows), "document_rows": 0,
        "fetch_attempts": 1, "counts_match": int(match), "check_note": "; ".join(notes) or None,
        "source": "api", "loaded_at": loaded_at}, "vote_id")


def year_dataset(api: EduskuntaApi, year: int, *, refresh: bool = False):
    return api.dataset("aanestys", exact("istuntovpvuosi", str(year)), sort=SORT,
                       refresh=stale(year, refresh))


def load_api_votes(api: EduskuntaApi, conn: sqlite3.Connection, *, first_year: int = FIRST_YEAR,
                   last_year: int | None = None, refresh: bool = False) -> dict:
    """Fetch every vote of ``first_year``..``last_year`` from api.eduskunta.fi and store it.

    Commits per year. ``incomplete`` lists years whose dataset did not match its count.
    """
    last_year = last_year or datetime.now(UTC).year
    stats = {"votes": 0, "kept": 0, "filled": 0, "new": 0, "updated": 0, "mismatches": 0,
             "incomplete": []}
    for year in range(first_year, last_year + 1):
        loaded_at = datetime.now(UTC).isoformat(timespec="seconds")
        ds = year_dataset(api, year, refresh=refresh)
        if not ds.complete:
            stats["incomplete"].append(f"{year}: {len(ds.rows)} of {ds.expected}, "
                                       f"{ds.duplicates} duplicates")
        for a in sorted(ds.rows.values(), key=lambda r: natural_key(r["aanestys"])):
            action = store_api_vote(conn, a["aanestys"], loaded_at)
            stats[action] += 1
            stats["votes"] += 1
        conn.commit()
        stats["mismatches"] = conn.execute(
            "SELECT count(*) FROM mp_vote_loads WHERE source = 'api' AND counts_match = 0"
        ).fetchone()[0]
        log.info("api votes %d: %d (%s)", year, len(ds.rows), stats)
    return stats
