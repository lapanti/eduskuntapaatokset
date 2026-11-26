"""What Jaa and Ei meant, from the session minutes (pöytäkirja, ``PTK n/yyyy vp``).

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

import logging
import re
import sqlite3
from dataclasses import dataclass

from eduskuntapaatokset.api import Client

log = logging.getLogger(__name__)

TABLE = "VaskiData"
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
    return _WS.sub(" ", _TAG.sub(" ", xml or "")).strip()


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


def load_directions(client: Client, conn: sqlite3.Connection, *, refresh: bool = False,
                    minutes_ids: list[str] | None = None) -> dict:
    """Fetch the minutes of every session in ``votes`` (or only *minutes_ids*) and set the
    direction columns.

    One VaskiData request per session (cached). Commits after each session, so an interrupted
    run resumes from the cache.
    """
    sessions = [r[0] for r in conn.execute(
        "SELECT DISTINCT minutes_id FROM votes WHERE minutes_id IS NOT NULL ORDER BY minutes_id")]
    if minutes_ids:
        sessions = [s for s in sessions if s in set(minutes_ids)]
    stats = {"sessions": len(sessions), "minutes_missing": 0, "votes": 0, "labelled": 0}
    for i, minutes_id in enumerate(sessions, 1):
        text = fetch_minutes_text(client, minutes_id, refresh=refresh)
        parsed = parse_minutes(text) if text else {}
        stats["minutes_missing"] += text is None
        for vote in conn.execute("SELECT * FROM votes WHERE minutes_id = ?", (minutes_id,)):
            d = direction_for(vote, parsed.get(vote["vote_number"]), found=text is not None)
            conn.execute(f"UPDATE votes SET {', '.join(f'{k} = :{k}' for k in d)} "
                         "WHERE vote_id = :vote_id", {**d, "vote_id": vote["vote_id"]})
            stats["votes"] += 1
            stats["labelled"] += d["jaa_label"] is not None
        conn.commit()
        if i % 50 == 0:
            log.info("minutes %d/%d", i, len(sessions))
    log.info("directions: %(labelled)d of %(votes)d votes labelled from %(sessions)d sessions "
             "(%(minutes_missing)d without minutes)", stats)
    return stats


def fetch_minutes_text(client: Client, minutes_id: str, *, refresh: bool = False) -> str | None:
    """All VaskiData documents filed under *minutes_id*, as one text. None if there are none."""
    docs = [r.get("XmlData") or "" for r in client.rows(TABLE, column="Eduskuntatunnus",
                                                        value=minutes_id, refresh=refresh)]
    return " ".join(xml_to_text(d) for d in docs) if docs else None
