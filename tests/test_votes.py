"""Rows are trimmed from real SaliDBAanestys records (fetched 2026-10-06)."""

import httpx

from eduskuntapaatokset.api import Client
from eduskuntapaatokset.db import connect
from eduskuntapaatokset.votes import load_votes, parse_title_labels, pick_language, vote_row

COLS = ["AanestysId", "KieliId", "IstuntoVPVuosi", "IstuntoNumero", "IstuntoPvm",
        "IstuntoAlkuaika", "AanestysNumero", "AanestysAlkuaika", "AanestysMitatoity",
        "AanestysOtsikko", "KohtaKasittelyVaihe", "KohtaOtsikko", "AanestysTulosJaa",
        "AanestysTulosEi", "AanestysTulosTyhjia", "AanestysTulosPoissa", "AanestysTulosYhteensa",
        "Url", "AanestysPoytakirja", "AanestysPoytakirjaUrl", "AanestysValtiopaivaasia",
        "AanestysValtiopaivaasiaUrl"]

FI_2015 = ["36091", "1", "2015", "28", "2015-06-30 00:00:00", "2015-06-30 14:00:50.077", "3",
           "2015-06-30 14:07:05.013", "0", "Pia Viitasen ehdotus 3 / Peter Östmanin ehdotus 2",
           "Ainoa käsittely", ("Hallituksen esitys eduskunnalle vuoden 2015 toiseksi "
                               "lisätalousarvioksi"), "168", "20", "0", "11", "199", "/aanestystulos/3/28/2015",
           "PTK 28/2015 vp", "/valtiopaivaasiakirjat/PTK+28/2015", "HE 9/2015 vp",
           "/valtiopaivaasiat/HE+9/2015"]
SV_2015 = ["36092", "2", *FI_2015[2:9], "Pia Viitanens förslag 3 / Peter Östmans förslag 2",
           *FI_2015[10:]]
# Swedish-only vote: no Finnish row with the same (year, session, number)
SV_ONLY = ["40001", "2", "2015", "28", "2015-06-30 00:00:00", "2015-06-30 14:00:50.077", "4",
           "2015-06-30 14:08:00", "1", "Betänkandet / X", *FI_2015[10:]]
# UTC-shifted IstuntoPvm, explicit JAA/EI title
FI_2026 = ["60001", "1", "2026", "90", "2026-10-01 21:00:00", "2026-10-02 10:00:01", "8",
           "2026-10-02 10:10:14", "0", "2 luvun 1 § : mietintö JAA / Ilmari Nurminen (vi 1 ) EI",
           "Toinen käsittely", "X", "95", "43", "0", "61", "199", "/aanestystulos/8/90/2026",
           "PTK 90/2026 vp", "/valtiopaivaasiakirjat/PTK+90/2026", "HE 1/2026 vp",
           "/valtiopaivaasiat/HE+1/2026"]


def _row(values):
    return dict(zip(COLS, values))


def test_parse_title_labels():
    assert parse_title_labels("Mietintö JAA / Hilkka Kempin ehdotus (vl) EI") == (
        "Mietintö", "Hilkka Kempin ehdotus (vl)")
    assert parse_title_labels("1. lakiehdotuksen hyväksyminen JAA, hylkääminen EI") == (
        "1. lakiehdotuksen hyväksyminen", "hylkääminen")
    assert parse_title_labels("Pia Viitasen ehdotus 3 / Peter Östmanin ehdotus 2") == (None, None)
    assert parse_title_labels("") == (None, None)


def test_vote_row_dates_urls_and_no_inferred_direction():
    r = vote_row(_row(FI_2026), "t")
    assert r["session_date"] == "2026-10-02"  # not IstuntoPvm's shifted 2026-10-01
    assert r["minutes_url"] == "https://www.eduskunta.fi/valtiopaivaasiakirjat/PTK+90/2026"
    assert (r["title_jaa_label"], r["title_ei_label"]) == (
        "2 luvun 1 § : mietintö", "Ilmari Nurminen (vi 1 )")
    assert "jaa_label" not in r  # direction only from the minutes
    old = vote_row(_row(FI_2015), "t")
    assert old["title_jaa_label"] is None and old["session_date"] == "2015-06-30"


def test_pick_language_prefers_finnish():
    picked = pick_language([_row(SV_2015), _row(FI_2015), _row(SV_ONLY)])
    assert sorted(r["AanestysId"] for r in picked) == ["36091", "40001"]


def test_load_votes_keeps_direction_on_reload(tmp_path):
    page = {"columnNames": COLS, "hasMore": False,
            "rowData": [SV_2015, FI_2015, SV_ONLY]}
    empty = {"columnNames": COLS, "hasMore": False, "rowData": []}

    def handler(request):
        return httpx.Response(200, json=page if request.url.params["columnValue"] == "2015"
                              else empty)

    conn = connect(tmp_path / "t.db")
    with Client(cache_dir=tmp_path / "c", delay=0, transport=httpx.MockTransport(handler)) as c:
        stats = load_votes(c, conn, first_year=2015, last_year=2016)
        assert stats == {"votes": 2, "swedish_only": 1, "finnish_only": 0, "annulled": 1,
                         "title_labels": 0, "draws": 2, "conflicts": 0, "foreign": 0,
                         "not_converged": []}
        conn.execute("UPDATE votes SET jaa_label = 'A' WHERE vote_id = 36091")
        load_votes(c, conn, first_year=2015, last_year=2015)
    assert conn.execute("SELECT jaa_label FROM votes WHERE vote_id = 36091").fetchone()[0] == "A"
    assert conn.execute("SELECT count(*) FROM votes").fetchone()[0] == 2


def test_load_votes_redraws_and_a_late_finnish_row_replaces_its_swedish_twin(tmp_path):
    # two pages, so draws can differ: FI_2015 comes back only on draw 2 (perPage 99)
    def pages(full):
        def handler(request):
            p = request.url.params
            first = FI_2015 if full and p["perPage"] == "99" else SV_2015
            rows = [first] if p["page"] == "0" else [SV_ONLY]
            return httpx.Response(200, json={"columnNames": COLS, "rowData": rows,
                                             "hasMore": p["page"] == "0"})
        return handler

    conn = connect(tmp_path / "t.db")
    with Client(cache_dir=tmp_path / "a", delay=0, transport=httpx.MockTransport(pages(False))) as c:
        stats = load_votes(c, conn, first_year=2015, last_year=2015)
    assert stats["swedish_only"] == 2 and stats["draws"] == 3  # two fruitless draws after the first
    with Client(cache_dir=tmp_path / "b", delay=0, transport=httpx.MockTransport(pages(True))) as c:
        stats = load_votes(c, conn, first_year=2015, last_year=2015)
    assert (stats["votes"], stats["swedish_only"], stats["draws"]) == (2, 1, 4)
    assert stats["finnish_only"] == 0 and stats["not_converged"] == []
    assert sorted(r[0] for r in conn.execute("SELECT vote_id FROM votes")) == [36091, 40001]


def test_load_votes_counts_finnish_only_and_filters_by_minutes(tmp_path):
    seen = []

    def handler(request):
        seen.append((request.url.params["columnName"], request.url.params["columnValue"]))
        return httpx.Response(200, json={"columnNames": COLS, "rowData": [FI_2026],
                                         "hasMore": False})

    conn = connect(tmp_path / "t.db")
    with Client(cache_dir=tmp_path / "c", delay=0, transport=httpx.MockTransport(handler)) as c:
        stats = load_votes(c, conn, minutes_id="PTK 90/2026 vp")
    assert seen == [("AanestysPoytakirja", "PTK 90/2026 vp")]
    assert (stats["votes"], stats["finnish_only"], stats["title_labels"]) == (1, 1, 1)
