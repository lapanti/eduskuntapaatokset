"""Sentences are verbatim from real minutes (PTK 28/2015, 36/2020, 19/2023, 24/2025 vp)."""

import json

import httpx

from eduskuntapaatokset.db import connect, upsert
from eduskuntapaatokset.eduskunta_api import EduskuntaApi
from eduskuntapaatokset.minutes import (
    MinutesSource,
    MinutesVote,
    direction_for,
    load_directions,
    parse_minutes,
    session_year,
    title_agrees,
    xml_to_text,
)

PTK_2015 = (
    "Äänestysjärjestys hyväksyttiin. 1) Kari Uotilan ehdotus 5 \"jaa\", Mats Nylundin ehdotus 1 "
    "\"ei\". Äänestyksen tulos: jaa 164, ei 22; poissa 13 (äänestys 1). Eduskunta hyväksyi tässä "
    "äänestyksessä Kari Uotilan ehdotuksen 5. 2) Mietintö \"jaa\", Kari Uotilan ehdotus 5 \"ei\". "
    "Äänestyksen tulos: jaa 116, ei 72; poissa 11 (äänestys 2). Eduskunta hyväksyi mietinnön. "
    "Äänestysjärjestys hyväksyttiin. 1) Pia Viitasen ehdotus 3 \"jaa\", Peter Östmanin ehdotus 2 "
    "\"ei\". Äänestyksen tulos: jaa 168, ei 20; poissa 11 (äänestys 3). Eduskunta hyväksyi"
)
PTK_2020 = (
    "Eduskunta hyväksyi tässä äänestyksessä Timo Heinosen ehdotuksen. 2) Päivi Räsäsen ehdotus "
    "”jaa”, Timo Heinosen ehdotus ”ei”. Äänestyksen tulos: jaa 42, ei 10; poissa 147 (äänestys 2)."
)
PTK_2023 = (
    "Eduskunta päätti, että ministeri Vilhelm Junnila nauttii eduskunnan luottamusta. 1) Sofia "
    "Virran ehdotus ”jaa”, Li Anderssonin ehdotus ”ei”. Äänestyksen tulos: jaa 92, ei 48, tyhjiä "
    "46; poissa 13 (äänestys 2)."
)
PTK_2025 = (
    "Eduskunta hyväksyi mietinnön. 2 luvun 1 § Mietintö ”jaa”, Ilmari Nurmisen ehdotus ”ei”. "
    "Äänestyksen tulos: jaa 95, ei 43; poissa 61 (äänestys 8)."
)


def test_parse_minutes_2015_uses_session_wide_number_not_item_counter():
    got = parse_minutes(PTK_2015)
    assert sorted(got) == [1, 2, 3]
    assert (got[2].jaa_label, got[2].ei_label) == ("Mietintö", "Kari Uotilan ehdotus 5")
    assert (got[3].jaa_label, got[3].ei_label) == ("Pia Viitasen ehdotus 3",
                                                   "Peter Östmanin ehdotus 2")
    assert (got[3].jaa, got[3].ei, got[3].tyhjia, got[3].poissa) == (168, 20, 0, 11)
    assert got[3].evidence == (
        "Pia Viitasen ehdotus 3 \"jaa\", Peter Östmanin ehdotus 2 \"ei\". Äänestyksen tulos: "
        "jaa 168, ei 20; poissa 11 (äänestys 3)")


def test_parse_minutes_typographic_quotes_blank_votes_and_section_prefix():
    assert parse_minutes(PTK_2020)[2].jaa_label == "Päivi Räsäsen ehdotus"
    v = parse_minutes(PTK_2023)[2]
    assert (v.jaa_label, v.ei_label, v.tyhjia, v.poissa) == (
        "Sofia Virran ehdotus", "Li Anderssonin ehdotus", 46, 13)
    v = parse_minutes(PTK_2025)[8]
    assert (v.jaa_label, v.ei_label) == ("2 luvun 1 § Mietintö", "Ilmari Nurmisen ehdotus")


def test_parse_minutes_reads_tags_not_position():
    text = "1) A:n ehdotus \"ei\", Mietintö \"jaa\". Äänestyksen tulos: jaa 1, ei 2; poissa 3 " \
           "(äänestys 5)."
    v = parse_minutes(text)[5]
    assert (v.jaa_label, v.ei_label) == ("Mietintö", "A:n ehdotus")


def test_parse_minutes_conflicting_repeat_is_ambiguous():
    a = "1) X \"jaa\", Y \"ei\". Äänestyksen tulos: jaa 1, ei 2; poissa 3 (äänestys 4). "
    b = "1) Y \"jaa\", X \"ei\". Äänestyksen tulos: jaa 1, ei 2; poissa 3 (äänestys 4)."
    assert parse_minutes(a + b) == {4: None}
    assert parse_minutes(a + a)[4] is not None


def test_xml_to_text():
    assert xml_to_text("<a><b>Mietintö</b> <i>”jaa”</i>,\n x</a>") == "Mietintö ”jaa” , x"


VOTE = {"jaa": 95, "ei": 43, "tyhjia": 0, "poissa": 61,
        "title_jaa_label": "2 luvun 1 § : mietintö", "title_ei_label": "Ilmari Nurminen (vi 1 )"}
MV = MinutesVote(8, "2 luvun 1 § Mietintö", "Ilmari Nurmisen ehdotus", 95, 43, 0, 61, "ev")


def test_direction_for_accepts_matching_tally_and_agreeing_title():
    d = direction_for(VOTE, MV, found=True)
    assert d == {"jaa_label": "2 luvun 1 § Mietintö", "ei_label": "Ilmari Nurmisen ehdotus",
                 "direction_source": "minutes", "evidence": "ev", "direction_note": "title_agrees"}


def test_direction_for_refuses_without_evidence_or_on_conflict():
    assert direction_for(VOTE, None, found=False)["direction_note"] == "minutes_missing"
    assert direction_for(VOTE, None, found=True)["jaa_label"] is None
    bad_tally = direction_for({**VOTE, "ei": 44}, MV, found=True)
    assert bad_tally["jaa_label"] is None and bad_tally["direction_note"].startswith("tally_")
    swapped = {**VOTE, "title_jaa_label": "Ilmari Nurminen (vi 1 )",
               "title_ei_label": "2 luvun 1 § : mietintö"}
    d = direction_for(swapped, MV, found=True)
    assert d["jaa_label"] is None and d["direction_note"] == "title_disagrees"


def test_omitted_zero_side_counts_as_zero():
    text = "1) Mietintö \"jaa\", hylkääminen \"ei\". Äänestyksen tulos: jaa 181, tyhjiä 1; " \
           "poissa 17 (äänestys 2)."
    v = parse_minutes(text)[2]
    assert (v.jaa, v.ei, v.tyhjia, v.poissa) == (181, 0, 1, 17)
    vote = {"jaa": 181, "ei": 0, "tyhjia": 1, "poissa": 17, "title_jaa_label": None}
    assert direction_for(vote, v, found=True)["jaa_label"] == "Mietintö"


def test_long_label_is_flagged_not_dropped():
    long = MinutesVote(1, "Toinen varapuhemies " + "x " * 40 + "Hyväksyminen", "Hylkääminen",
                       95, 43, 0, 61, "ev")
    d = direction_for({**VOTE, "title_jaa_label": None}, long, found=True)
    assert d["jaa_label"] is not None and d["direction_note"] == "label_untrimmed"


def test_title_agrees():
    assert title_agrees("Mietintö", "Hilkka Kempin ehdotus (vl)", "Mietintö",
                        "Hilkka Kempin ehdotus") is True
    assert title_agrees("x", "y", "Mietintö", "Kempin ehdotus") is None


def test_xml_to_text_decodes_entities():
    # raw XML from asiakirjat/edktunnus/{id}/xml (PTK 70/2015 vp)
    assert xml_to_text("<p>Mietintö &quot;jaa&quot;, B &quot;ei&quot;.</p>") == \
        'Mietintö "jaa", B "ei".'


# -- MinutesSource / load_directions against a fake api.eduskunta.fi ----------------------------

LINE = ("Mietintö ”jaa”, Ilmari Nurmisen ehdotus ”ei”. Äänestyksen tulos: jaa 95, ei 43; "
        "poissa 61 (äänestys 8).")


def doc(edk, ident, typ, text, lang="fi"):
    return {"id": edk, "type": "Asiakirja", "asiakirja": {
        "edktunnus": edk, "eduskuntatunnus": ident, "asiakirjatyyppikoodi": typ,
        "kielikoodi": lang, "fullText": text}}


def fake_api(tmp_path, by_query, xml=None, short=()):
    """by_query: {(year, type) or eduskuntatunnus: [results]}; xml: {edktunnus: raw XML};
    *short*: years whose /search/count is one more than the dataset."""
    jobs = {}

    def terms(body):
        e = body.get("expression") or {}
        return {t["property"]: t["stringValue"] for t in e.get("and", [e])}

    def results_for(body):
        t = terms(body)
        if "eduskuntatunnus" in t:
            return by_query.get(t["eduskuntatunnus"], [])
        return by_query.get((t["valtiopaivavuosi"], t["asiakirjatyyppikoodi"]), [])

    def handler(request):
        path = request.url.path
        if path.endswith("/search/count"):
            body = json.loads(request.content)
            extra = terms(body).get("valtiopaivavuosi") in short
            return httpx.Response(200, json={"count": len(results_for(body)) + extra})
        if path.endswith("/search/dataset"):
            jid = f"j{len(jobs)}"
            jobs[jid] = results_for(json.loads(request.content))
            return httpx.Response(202, json={"jobId": jid})
        if "/search/dataset/status/" in path:
            jid = path.rsplit("/", 1)[1]
            return httpx.Response(200, json={"status": "COMPLETED",
                                             "resultUrl": f"https://s3.example/{jid}"})
        if request.url.host == "s3.example":
            rows = jobs[path.strip("/")]
            return httpx.Response(200, content="\n".join(json.dumps(r) for r in rows).encode())
        if path.endswith("/xml") and xml and path.split("/")[-2] in xml:
            return httpx.Response(200, text=xml[path.split("/")[-2]])
        return httpx.Response(404, json={"message": "not found"})

    return EduskuntaApi(cache_dir=tmp_path / "cache", get_delay=0, post_delay=0, poll_interval=0,
                        transport=httpx.MockTransport(handler))


def test_session_year():
    assert session_year("PTK 94/2026 vp") == 2026
    assert session_year("PR 73/2023 rd") is None


def test_source_uses_the_year_ptk_and_falls_back_to_session_documents_and_xml(tmp_path):
    by_query = {
        ("2025", "PTK"): [doc("E1", "PTK 24/2025 vp", "PTK", "Pöytäkirja. " + LINE),
                          doc("E2", "PTK 24/2025 vp", "PTK", "Protokoll", lang="sv"),
                          doc("E3", "PTK 25/2025 vp", "PTK", "")],  # empty in the index
        "PTK 26/2025 vp": [doc("E4", "PTK 26/2025 vp", "PTKAK", "")],
    }
    xml = {"E3": "<p>" + LINE.replace("”", "&quot;") + "</p>", "E4": "<p>" + LINE + "</p>"}
    with fake_api(tmp_path, by_query, xml) as api:
        src = MinutesSource(api)
        assert parse_minutes(src.text("PTK 24/2025 vp"))[8].jaa_label == "Mietintö"
        assert parse_minutes(src.text("PTK 25/2025 vp"))[8].ei_label == "Ilmari Nurmisen ehdotus"
        assert parse_minutes(src.text("PTK 26/2025 vp"))[8].jaa == 95
        assert src.text("PTK 27/2025 vp") is None  # no document at all
        assert src.text("PR 1/2025 rd") is None
    assert src.fallbacks == ["PTK 26/2025 vp", "PTK 27/2025 vp"]
    assert src.xml_documents == ["E3", "E4"]


def test_load_directions_sets_labels_and_leaves_incomplete_years_alone(tmp_path):
    conn = connect(tmp_path / "t.db")
    for vid, mid, year in ((1, "PTK 24/2025 vp", 2025), (2, "PTK 3/2024 vp", 2024)):
        upsert(conn, "votes", {"vote_id": vid, "minutes_id": mid, "language": "fi",
                               "session_year": year, "session_number": 1, "vote_number": 8,
                               "jaa": 95, "ei": 43, "tyhjia": 0, "poissa": 61,
                               "jaa_label": "kept", "source_url": "x", "loaded_at": "x"},
               "vote_id")
    conn.commit()
    by_query = {("2025", "PTK"): [doc("E1", "PTK 24/2025 vp", "PTK", LINE)]}
    with fake_api(tmp_path, by_query, short={"2024"}) as api:
        stats = load_directions(api, conn)
    assert stats == {"sessions": 2, "incomplete": 1, "votes": 1, "labelled": 1,
                     "votes_without_minutes": 0, "fallback_sessions": 0, "xml_documents": 0}
    assert dict(conn.execute("SELECT vote_id, jaa_label FROM votes").fetchall()) == \
        {1: "Mietintö", 2: "kept"}


def test_load_directions_leaves_a_session_alone_when_a_document_has_no_text(tmp_path):
    conn = connect(tmp_path / "t.db")
    upsert(conn, "votes", {"vote_id": 1, "minutes_id": "PTK 73/2023 vp", "language": "fi",
                           "session_year": 2023, "session_number": 73, "vote_number": 8,
                           "jaa": 95, "ei": 43, "tyhjia": 0, "poissa": 61, "jaa_label": "kept",
                           "source_url": "x", "loaded_at": "x"}, "vote_id")
    conn.commit()
    by_query = {("2023", "PTK"): [doc("E9", "PTK 73/2023 vp", "PTK", "")]}  # and no XML
    with fake_api(tmp_path, by_query) as api:
        stats = load_directions(api, conn)
    assert (stats["incomplete"], stats["votes"]) == (1, 0)
    assert conn.execute("SELECT jaa_label FROM votes").fetchone()[0] == "kept"


def _vote(conn, vid, mid, label):
    upsert(conn, "votes", {"vote_id": vid, "minutes_id": mid, "language": "fi",
                           "session_year": 2025, "session_number": 1, "vote_number": vid,
                           "jaa": 95, "ei": 43, "tyhjia": 0, "poissa": 61, "jaa_label": label,
                           "source_url": "x", "loaded_at": "x"}, "vote_id")


def test_load_directions_keeps_labels_when_the_session_has_no_document(tmp_path):
    conn = connect(tmp_path / "t.db")
    _vote(conn, 1, "PTK 30/2025 vp", "kept")  # labelled before, no document now
    _vote(conn, 2, "PTK 30/2025 vp", None)
    conn.commit()
    with fake_api(tmp_path, {}) as api:
        stats = load_directions(api, conn)
    assert (stats["votes"], stats["votes_without_minutes"]) == (1, 1)
    rows = conn.execute("SELECT vote_id, jaa_label, direction_note FROM votes ORDER BY 1")
    assert [tuple(r) for r in rows] == [(1, "kept", None), (2, None, "minutes_missing")]


def test_load_directions_survives_an_http_error_and_submits_a_failed_year_once(tmp_path):
    conn = connect(tmp_path / "t.db")
    for vid, mid in ((1, "PTK 31/2025 vp"), (2, "PTK 32/2025 vp")):
        _vote(conn, vid, mid, "kept")
    conn.commit()
    jobs = []

    def handler(request):
        if request.url.path.endswith("/search/count"):
            return httpx.Response(200, json={"count": 1})
        jobs.append(request.url.path)
        return httpx.Response(403, json={"message": "forbidden"})

    with EduskuntaApi(cache_dir=tmp_path / "cache", get_delay=0, post_delay=0, poll_interval=0,
                      transport=httpx.MockTransport(handler)) as api:
        stats = load_directions(api, conn)
    assert (stats["sessions"], stats["incomplete"]) == (2, 2)
    assert len(jobs) == 1  # the year's job is not resubmitted for the second session
    assert [r[0] for r in conn.execute("SELECT jaa_label FROM votes")] == ["kept", "kept"]
