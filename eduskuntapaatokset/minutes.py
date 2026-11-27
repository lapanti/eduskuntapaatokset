"""What Jaa and Ei meant, from the session minutes (pöytäkirja, ``PTK n/yyyy vp``).

The text is the ``fullText`` of the ``asiakirja`` search results of api.eduskunta.fi (see
``MinutesSource``); until 2026-11 it was avoindata ``VaskiData.XmlData``, and the two parse to the
same labels (README, "Directions"). ``GET /asiakirjat/eduskuntatunnus/PTK n/yyyy vp`` is not used:
it returned 10 of the session's 20 documents on one day and none the next.

The minutes state every roll call as one sentence pair::

    1) Pia Viitasen ehdotus 3 "jaa", Peter Östmanin ehdotus 2 "ei".
    Äänestyksen tulos: jaa 168, ei 20; poissa 11 (äänestys 3).

``(äänestys N)`` is the session-wide vote number (= ``AanestysNumero``); the leading ``1)`` only
counts within one agenda item and is ignored. Labels are read by their quoted tag, not by
position, and quotes are straight or typographic. A match is accepted only when the stated tally
equals the vote row's own totals; otherwise ``jaa_label``/``ei_label`` stay NULL and
``direction_note`` says why. Nothing is inferred from title order.
"""

from __future__ import annotations

import html
import logging
import re
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass

import httpx

from eduskuntapaatokset.eduskunta_api import DatasetError, EduskuntaApi, all_of, exact, stale

log = logging.getLogger(__name__)

CATEGORY = "asiakirja"
SORT = [{"property": "edktunnus", "ascending": True}]
LANG = "fi"
_MINUTES_ID = re.compile(r"^PTK \d+/(?P<year>\d{4}) vp$")
LONG_LABEL = 80  # longer labels are flagged: trust `evidence`, not the label

_Q = "[\"“”„]"
# Anchor on "Äänestyksen tulos: <tally> (äänestys N)", then match the label pair in the short
# window right before it: a single regex with a leading label group was quadratic on 360 kB texts.
_RESULT = re.compile(r"Äänestyksen tulos:\s*(?P<tally>[^()]{1,120}?)\s*\(äänestys (?P<n>\d+)\)",
                     re.IGNORECASE)
# "<A> "jaa", <B> "ei"." ending the window — tags in either order
_PAIR = re.compile(
    rf"(?P<a>[^\"“”„]{{1,400}})\s*{_Q}(?P<ta>jaa|ei){_Q}\s*,\s*"
    rf"(?P<b>[^\"“”„]{{1,400}}?)\s*{_Q}(?P<tb>jaa|ei){_Q}\s*\.?\s*$",
    re.IGNORECASE,
)
_WINDOW = 900
# sentence start inside the label run: ". " before an upper-case letter or digit, or "N) "
_SENTENCE_START = re.compile(r"(?:^|\.\s+(?=[A-ZÅÄÖ0-9])|\b\d{1,3}\)\s+)")
_TAG = re.compile(r"<[^>]+>")
_WS = re.compile(r"\s+")


@dataclass(frozen=True)
class MinutesVote:
    vote_number: int
    jaa_label: str
    ei_label: str
    jaa: int | None
    ei: int | None
    tyhjia: int
    poissa: int | None
    evidence: str


def xml_to_text(xml: str) -> str:
    """Tags dropped, entities decoded (the raw XML of api.eduskunta.fi has ``&quot;jaa&quot;``),
    whitespace collapsed."""
    return _WS.sub(" ", html.unescape(_TAG.sub(" ", xml or ""))).strip()


def _label(run: str) -> str:
    """Trim the label to its own sentence: drop preceding sentences and an ``N)`` counter."""
    starts = [m.end() for m in _SENTENCE_START.finditer(run)]
    return run[starts[-1] if starts else 0:].strip(" ,.;:")


def _count(tally: str, word: str) -> int | None:
    m = re.search(rf"\b{word}\s+(\d+)", tally, re.IGNORECASE)
    return int(m[1]) if m else None


def parse_minutes(text: str) -> dict[int, MinutesVote | None]:
    """Every roll call stated in *text*, by vote number. ``None`` marks a number stated twice
    with different labels (ambiguous, so unusable)."""
    out: dict[int, MinutesVote | None] = {}
    for r in _RESULT.finditer(text):
        offset = max(0, r.start() - _WINDOW)
        m = _PAIR.search(text, offset, r.start())
        if not m or m["ta"].lower() == m["tb"].lower():
            continue
        a, b = _label(m["a"]), _label(m["b"])
        jaa_label, ei_label = (a, b) if m["ta"].lower() == "jaa" else (b, a)
        n = int(r["n"])
        evidence = text[m.start("a"):r.end()]
        evidence = evidence[evidence.find(a):] if a and a in evidence else evidence
        tally = r["tally"]
        # the minutes omit a zero side ("jaa 181, tyhjiä 1; poissa 17" means ei 0)
        mv = MinutesVote(n, jaa_label, ei_label, _count(tally, "jaa") or 0,
                         _count(tally, "ei") or 0, _count(tally, "tyhjiä") or 0,
                         _count(tally, "poissa"), evidence.strip())
        if n in out and (out[n] is None or (out[n].jaa_label, out[n].ei_label)
                         != (jaa_label, ei_label)):
            out[n] = None
        else:
            out[n] = mv
    return out


_STEM = re.compile(r"[a-zåäö]{4,}")


def _stems(s: str | None) -> set[str]:
    return {w[:5] for w in _STEM.findall((s or "").casefold())}


def title_agrees(title_jaa: str, title_ei: str, jaa_label: str, ei_label: str) -> bool | None:
    """Do explicit-title labels point the same way as the minutes? None = cannot tell."""
    same = len(_stems(title_jaa) & _stems(jaa_label)) + len(_stems(title_ei) & _stems(ei_label))
    swapped = len(_stems(title_jaa) & _stems(ei_label)) + len(_stems(title_ei) & _stems(jaa_label))
    if same == swapped:
        return None
    return same > swapped


def direction_for(vote: sqlite3.Row | dict, mv: MinutesVote | None, *,
                  found: bool) -> dict:
    """The direction columns for one vote given what its minutes say."""
    none = {"jaa_label": None, "ei_label": None, "direction_source": None, "evidence": None}
    if not found:
        return {**none, "direction_note": "minutes_missing"}
    if mv is None:
        return {**none, "direction_note": "not_in_minutes_or_ambiguous"}
    if (mv.jaa, mv.ei, mv.tyhjia, mv.poissa) != (vote["jaa"], vote["ei"], vote["tyhjia"] or 0,
                                                 vote["poissa"]):
        return {**none, "evidence": mv.evidence,
                "direction_note": f"tally_mismatch: minutes jaa {mv.jaa} ei {mv.ei} "
                                  f"tyhjiä {mv.tyhjia} poissa {mv.poissa}"}
    notes = []
    if max(len(mv.jaa_label), len(mv.ei_label)) > LONG_LABEL:
        # a speaker heading or motion text ran into the label without a full stop
        notes.append("label_untrimmed")
    if vote["title_jaa_label"]:
        agrees = title_agrees(vote["title_jaa_label"], vote["title_ei_label"],
                              mv.jaa_label, mv.ei_label)
        if agrees is False:
            return {**none, "evidence": mv.evidence, "direction_note": "title_disagrees"}
        notes.append("title_agrees" if agrees else "title_unclear")
    return {"jaa_label": mv.jaa_label, "ei_label": mv.ei_label, "direction_source": "minutes",
            "evidence": mv.evidence, "direction_note": ",".join(notes) or None}


def session_year(minutes_id: str) -> int | None:
    m = _MINUTES_ID.match(minutes_id or "")
    return int(m["year"]) if m else None


class MinutesSource:
    """Minutes text per ``PTK n/yyyy vp`` from api.eduskunta.fi, one dataset per year.

    A year's dataset is every Finnish ``PTK`` document of that ``valtiopaivavuosi``; a session
    with none there falls back to every document filed under its ``eduskuntatunnus`` (the agenda
    item parts ``PTKAK`` and the summary ``PTKPS``). A document whose ``fullText`` is empty in
    the search index (all of ``PTK 73/2023 vp``, 2026-11-26) is read from its raw XML instead
    (``asiakirjat/edktunnus/{id}/xml``). A year whose dataset is short is not used: its sessions
    are reported as incomplete and left untouched.
    """

    def __init__(self, api: EduskuntaApi, *, refresh: bool = False):
        self.api = api
        self.refresh = refresh
        self._years: dict[int, dict[str, list[dict]] | None] = {}
        self.fallbacks: list[str] = []  # sessions without a PTK document
        self.xml_documents: list[str] = []  # edktunnus read from raw XML

    def _year(self, year: int) -> dict[str, list[dict]] | None:
        if year not in self._years:
            try:
                ds = self.api.dataset(CATEGORY, all_of(exact("valtiopaivavuosi", str(year)),
                                                       exact("asiakirjatyyppikoodi", "PTK")),
                                      sort=SORT, refresh=stale(year, self.refresh))
            except (DatasetError, httpx.HTTPError) as e:
                # remembered, so a failed or stuck job is not resubmitted for every session
                log.error("minutes %d: dataset failed (%s); year skipped", year, e)
                self._years[year] = None
                return None
            if not ds.complete:
                log.error("minutes %d: dataset has %d rows (%d duplicates), count says %d; "
                          "year skipped", year, len(ds.rows), ds.duplicates, ds.expected)
                self._years[year] = None
            else:
                by_id: dict[str, list[dict]] = {}
                for r in ds.rows.values():
                    a = r.get("asiakirja") or {}
                    if a.get("kielikoodi") == LANG:
                        by_id.setdefault(a.get("eduskuntatunnus"), []).append(a)
                self._years[year] = by_id
        return self._years[year]

    def _doc_text(self, a: dict) -> str:
        if (a.get("fullText") or "").strip():
            return xml_to_text(a["fullText"])
        text = xml_to_text(self.api.document_xml(a["edktunnus"], refresh=self.refresh) or "")
        if not text:
            # a missing part must not turn the session's stored labels into "not in minutes"
            raise DatasetError(f"{a['edktunnus']}: no fullText and no XML")
        self.xml_documents.append(a["edktunnus"])
        return text

    def _docs_text(self, docs: list[dict]) -> str:
        docs = sorted(docs, key=lambda a: a.get("edktunnus") or "")
        return " ".join(self._doc_text(a) for a in docs)

    def text(self, minutes_id: str) -> str | None:
        """The minutes as one text; None if the API has no document for the session.

        Raises ``DatasetError`` when the documents cannot be fetched completely.
        """
        year = session_year(minutes_id)
        if year is None:  # e.g. the Swedish "PR n/yyyy rd" ids of two votes
            return None
        docs = self._year(year)
        if docs is None:
            raise DatasetError(f"minutes {year}: incomplete dataset")
        if minutes_id in docs:
            return self._docs_text(docs[minutes_id])
        ds = self.api.dataset(CATEGORY, exact("eduskuntatunnus", minutes_id), sort=SORT,
                              refresh=stale(year, self.refresh))
        if not ds.complete:
            raise DatasetError(f"{minutes_id}: dataset {len(ds.rows)} rows, {ds.expected} expected")
        found = [r["asiakirja"] for r in ds.rows.values()
                 if (r.get("asiakirja") or {}).get("kielikoodi") == LANG]
        self.fallbacks.append(minutes_id)
        return self._docs_text(found) if found else None


def directions(source: MinutesSource, conn: sqlite3.Connection,
               minutes_ids: list[str] | None = None) -> Iterator[tuple[str, dict | None]]:
    """``(minutes_id, {vote_id: direction columns})`` per session; the dict is None when the
    session's minutes could not be fetched completely (leave its votes untouched)."""
    sessions = [r[0] for r in conn.execute(
        "SELECT DISTINCT minutes_id FROM votes WHERE minutes_id IS NOT NULL ORDER BY minutes_id")]
    if minutes_ids:
        wanted = set(minutes_ids)
        sessions = [s for s in sessions if s in wanted]
    for minutes_id in sessions:
        try:
            text = source.text(minutes_id)
        except (DatasetError, httpx.HTTPError) as e:
            # one unreachable session must not stop the run or clear its stored labels
            log.error("%s: %s", minutes_id, e)
            yield minutes_id, None
            continue
        parsed = parse_minutes(text) if text else {}
        out = {}
        for vote in conn.execute("SELECT * FROM votes WHERE minutes_id = ?", (minutes_id,)):
            if text is None and vote["jaa_label"] is not None:
                # no minutes now, labelled from minutes before: keep the stored direction
                log.warning("%s: no minutes document; vote %s keeps its stored labels",
                            minutes_id, vote["vote_id"])
                continue
            out[vote["vote_id"]] = direction_for(vote, parsed.get(vote["vote_number"]),
                                                 found=text is not None)
        yield minutes_id, out


def load_directions(api: EduskuntaApi, conn: sqlite3.Connection, *, refresh: bool = False,
                    minutes_ids: list[str] | None = None) -> dict:
    """Fetch the minutes of every session in ``votes`` (or only *minutes_ids*) and set the
    direction columns. Commits after each session; datasets are cached, so a rerun is offline.
    """
    source = MinutesSource(api, refresh=refresh)
    stats = {"sessions": 0, "incomplete": 0, "votes": 0, "labelled": 0,
             "votes_without_minutes": 0}
    for i, (minutes_id, by_vote) in enumerate(directions(source, conn, minutes_ids), 1):
        stats["sessions"] += 1
        if by_vote is None:
            stats["incomplete"] += 1
            continue
        for vote_id, d in by_vote.items():
            stats["votes_without_minutes"] += d["direction_note"] == "minutes_missing"
            conn.execute(f"UPDATE votes SET {', '.join(f'{k} = :{k}' for k in d)} "
                         "WHERE vote_id = :vote_id", {**d, "vote_id": vote_id})
            stats["votes"] += 1
            stats["labelled"] += d["jaa_label"] is not None
        conn.commit()
        if i % 50 == 0:
            log.info("minutes %d sessions", i)
    stats["fallback_sessions"] = len(source.fallbacks)
    stats["xml_documents"] = len(source.xml_documents)
    log.info("directions: %(labelled)d of %(votes)d votes labelled from %(sessions)d sessions "
             "(%(votes_without_minutes)d votes without minutes, %(incomplete)d sessions incomplete, "
             "%(fallback_sessions)d without a PTK document, %(xml_documents)d documents read as XML)",
             stats)
    return stats
