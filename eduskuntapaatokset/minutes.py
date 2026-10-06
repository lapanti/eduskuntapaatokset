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

_Q = "[\"“”„]"
# "<A> "jaa", <B> "ei". Äänestyksen tulos: <tally> (äänestys N)" — tags in either order
_VOTE = re.compile(
    rf"(?P<a>[^\"“”„]{{1,400}}?)\s*{_Q}(?P<ta>jaa|ei){_Q}\s*,\s*"
    rf"(?P<b>[^\"“”„]{{1,400}}?)\s*{_Q}(?P<tb>jaa|ei){_Q}\s*\.?\s*"
    r"Äänestyksen tulos:\s*(?P<tally>[^()]{1,120}?)\s*\(äänestys (?P<n>\d+)\)",
    re.IGNORECASE,
)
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
    for m in _VOTE.finditer(text):
        if m["ta"].lower() == m["tb"].lower():
            continue
        a, b = _label(m["a"]), _label(m["b"])
        jaa_label, ei_label = (a, b) if m["ta"].lower() == "jaa" else (b, a)
        n = int(m["n"])
        start = m.start("a") + (len(m["a"]) - len(m["a"].lstrip()))
        evidence = text[start:m.end()]
        evidence = evidence[evidence.find(a):] if a and a in evidence else evidence
        mv = MinutesVote(n, jaa_label, ei_label, _count(m["tally"], "jaa"),
                         _count(m["tally"], "ei"), _count(m["tally"], "tyhjiä") or 0,
                         _count(m["tally"], "poissa"), evidence.strip())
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
    note = None
    if vote["title_jaa_label"]:
        agrees = title_agrees(vote["title_jaa_label"], vote["title_ei_label"],
                              mv.jaa_label, mv.ei_label)
        if agrees is False:
            return {**none, "evidence": mv.evidence, "direction_note": "title_disagrees"}
        note = "title_agrees" if agrees else "title_unclear"
    return {"jaa_label": mv.jaa_label, "ei_label": mv.ei_label, "direction_source": "minutes",
            "evidence": mv.evidence, "direction_note": note}


def fetch_minutes_text(client: Client, minutes_id: str, *, refresh: bool = False) -> str | None:
    """All VaskiData documents filed under *minutes_id*, as one text. None if there are none."""
    docs = [r.get("XmlData") or "" for r in client.rows(TABLE, column="Eduskuntatunnus",
                                                        value=minutes_id, refresh=refresh)]
    return " ".join(xml_to_text(d) for d in docs) if docs else None
