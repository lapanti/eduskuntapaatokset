"""Sentences are verbatim from real minutes (PTK 28/2015, 36/2020, 19/2023, 24/2025 vp)."""

from eduskuntapaatokset.minutes import (
    MinutesVote,
    direction_for,
    parse_minutes,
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
