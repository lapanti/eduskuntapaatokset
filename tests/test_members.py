"""Fixtures are trimmed from real MemberOfParliament.XmlDataFi rows (fetched 2026-10-06)."""

import functools

import httpx
from click.testing import CliRunner

from eduskuntapaatokset import cli
from eduskuntapaatokset.api import Client
from eduskuntapaatokset.db import connect
from eduskuntapaatokset.members import load_members, parse_date, parse_henkilo

HEAD = '<?xml version="1.0" standalone="no"?>'

# Current MP: current district + group, two minister posts (one open-ended), a past group role
# under TehtavatAiemmissaEduskuntaryhmissa that must NOT become a group membership.
ADLERCREUTZ = HEAD + (
    '<Henkilo kieliKoodi="FI" tyyppiKoodi="Kansanedustaja"><HenkiloNro>1306</HenkiloNro>'
    "<EtunimetNimi>Anders Ernst</EtunimetNimi><SukuNimi>Adlercreutz</SukuNimi>"
    "<LajitteluNimi>adlercreutz anders</LajitteluNimi><KutsumaNimi>Anders</KutsumaNimi>"
    "<Ammatti>arkkitehti, yrittäjä</Ammatti><SyntymaPvm>1970</SyntymaPvm>"
    "<SyntymaPaikka>Helsinki</SyntymaPaikka><KuolemaPvm/><SukuPuoliKoodi>Mies</SukuPuoliKoodi>"
    "<NykyinenKotikunta>Kirkkonummi</NykyinenKotikunta><KansanedustajuusPaattynytPvm/>"
    "<Vaalipiirit><NykyinenVaalipiiri><Nimi>Uudenmaan vaalipiiri</Nimi><AlkuPvm>22.04.2015</AlkuPvm>"
    "<Tunnus>uus02</Tunnus></NykyinenVaalipiiri><EdellisetVaalipiirit/></Vaalipiirit>"
    "<Edustajatoimet><Edustajatoimi><AlkuPvm>22.04.2015</AlkuPvm></Edustajatoimi></Edustajatoimet>"
    "<Eduskuntaryhmat><NykyinenEduskuntaryhma><Nimi>Ruotsalainen eduskuntaryhmä</Nimi>"
    "<Tunnus>r01</Tunnus><AlkuPvm>22.04.2015</AlkuPvm></NykyinenEduskuntaryhma>"
    "<EdellisetEduskuntaryhmat/><TehtavatEduskuntaryhmassa/><TehtavatAiemmissaEduskuntaryhmissa>"
    "<Eduskuntaryhma><Nimi>Ruotsalainen eduskuntaryhmä</Nimi><Tunnus>r01</Tunnus><ToimielinNimi/>"
    "<ToimielinTunnus/><Tehtava><Rooli>puheenjohtaja</Rooli><AlkuPvm>07.06.2019</AlkuPvm>"
    "<LoppuPvm>19.06.2023</LoppuPvm></Tehtava></Eduskuntaryhma></TehtavatAiemmissaEduskuntaryhmissa>"
    "</Eduskuntaryhmat><ValtioneuvostonJasenyydet><Jasenyys><Ministeriys>Ministeri</Ministeriys>"
    "<Nimi>eurooppa- ja omistajaohjausministeri</Nimi><Hallitus>Orpo</Hallitus>"
    "<AlkuPvm>20.06.2023</AlkuPvm><LoppuPvm>05.07.2024</LoppuPvm></Jasenyys><Jasenyys>"
    "<Ministeriys>Ministeri</Ministeriys><Nimi>opetusministeri</Nimi><Hallitus>Orpo</Hallitus>"
    "<AlkuPvm>05.07.2024</AlkuPvm></Jasenyys></ValtioneuvostonJasenyydet></Henkilo>"
)

# Historical MP: empty current shells, two terms, two past districts, one past group with two
# Jasenyys spans, an EntNimi/Nimi shell, and an all-empty minister shell.
AALTONEN = HEAD + (
    '<Henkilo kieliKoodi="FI" tyyppiKoodi="Kansanedustaja"><HenkiloNro>102</HenkiloNro>'
    "<EtunimetNimi>Markus Sakari</EtunimetNimi><SukuNimi> Aaltonen</SukuNimi>"
    "<LajitteluNimi>aaltonen markus</LajitteluNimi><KutsumaNimi>Markus</KutsumaNimi>"
    "<Ammatti>taloustieteiden maisteri</Ammatti><SyntymaPvm>1946</SyntymaPvm>"
    "<SyntymaPaikka>Seinäjoki</SyntymaPaikka><KuolemaPvm/><SukuPuoliKoodi>Mies</SukuPuoliKoodi>"
    "<NykyinenKotikunta/><KansanedustajuusPaattynytPvm>23.03.1999</KansanedustajuusPaattynytPvm>"
    "<Vaalipiirit><NykyinenVaalipiiri><Nimi/><AlkuPvm/><Tunnus/></NykyinenVaalipiiri>"
    "<EdellisetVaalipiirit><VaaliPiiri><Nimi>Vaasan läänin vaalipiiri</Nimi>"
    "<AlkuPvm>27.09.1975</AlkuPvm><LoppuPvm>21.03.1991</LoppuPvm><Tunnus>vaa03</Tunnus></VaaliPiiri>"
    "<VaaliPiiri><Nimi>Vaasan läänin vaalipiiri</Nimi><AlkuPvm>24.03.1995</AlkuPvm>"
    "<LoppuPvm>23.03.1999</LoppuPvm><Tunnus>vaa03</Tunnus></VaaliPiiri></EdellisetVaalipiirit>"
    "</Vaalipiirit><Edustajatoimet><Edustajatoimi><AlkuPvm>27.09.1975</AlkuPvm>"
    "<LoppuPvm>21.03.1991</LoppuPvm></Edustajatoimi><Edustajatoimi><AlkuPvm>24.03.1995</AlkuPvm>"
    "<LoppuPvm>23.03.1999</LoppuPvm></Edustajatoimi></Edustajatoimet>"
    "<Eduskuntaryhmat><NykyinenEduskuntaryhma><Nimi/><EntNimi><Nimi/><AlkuPvm/><LoppuPvm/>"
    "</EntNimi><Tunnus/><AlkuPvm/></NykyinenEduskuntaryhma><EdellisetEduskuntaryhmat>"
    "<Eduskuntaryhma><Nimi>Sosialidemokraattinen eduskuntaryhmä</Nimi><EntNimi><Nimi/><AlkuPvm/>"
    "<LoppuPvm/></EntNimi><Tunnus>sd01</Tunnus><Jasenyys><AlkuPvm>27.09.1975</AlkuPvm>"
    "<LoppuPvm>21.03.1991</LoppuPvm><AikaJakso/></Jasenyys><Jasenyys><AlkuPvm>24.03.1995</AlkuPvm>"
    "<LoppuPvm>23.03.1999</LoppuPvm><AikaJakso/></Jasenyys></Eduskuntaryhma>"
    "</EdellisetEduskuntaryhmat><TehtavatEduskuntaryhmassa><Eduskuntaryhma><Nimi/><EntNimi><Nimi/>"
    "<AlkuPvm/><LoppuPvm/></EntNimi><Tunnus/><ToimielinNimi/><ToimielinTunnus/><Tehtava><Rooli/>"
    "<AlkuPvm/><LoppuPvm/><AikaJakso/></Tehtava></Eduskuntaryhma></TehtavatEduskuntaryhmassa>"
    "</Eduskuntaryhmat><ValtioneuvostonJasenyydet><Jasenyys><Ministeriys/><Nimi/><Hallitus/>"
    "<AlkuPvm/><LoppuPvm/></Jasenyys></ValtioneuvostonJasenyydet></Henkilo>"
)

# No tyyppiKoodi attribute, year-only death date, no Vaalipiirit/Eduskuntaryhmat at all.
DONNER = HEAD + (
    '<Henkilo kieliKoodi="FI"><HenkiloNro>109</HenkiloNro><EtunimetNimi>Jörn Johan</EtunimetNimi>'
    "<SukuNimi>Donner</SukuNimi><KutsumaNimi>Jörn</KutsumaNimi><SyntymaPvm/>"
    "<KuolemaPvm>2020</KuolemaPvm><KansanedustajuusPaattynytPvm>21.04.2015"
    "</KansanedustajuusPaattynytPvm></Henkilo>"
)


def test_parse_date():
    assert parse_date("22.04.2015") == "2015-04-22"
    assert parse_date("1.2.1999") == "1999-02-01"
    assert parse_date("1970") == "1970"
    assert parse_date("") is None
    assert parse_date(None) is None
    assert parse_date("1991-") == "1991-"  # kept verbatim, not dropped


def test_parse_henkilo_current():
    m = parse_henkilo(ADLERCREUTZ)
    assert (m.person_id, m.last_name, m.first_name) == (1306, "Adlercreutz", "Anders")
    assert m.person_type == "Kansanedustaja"
    assert (m.birth_year, m.home_municipality, m.mp_ended_date) == (1970, "Kirkkonummi", None)
    assert (m.current_district_code, m.current_group_code) == ("uus02", "r01")
    assert m.terms == [{"start_date": "2015-04-22", "end_date": None}]
    assert m.districts == [{"code": "uus02", "name": "Uudenmaan vaalipiiri",
                            "start_date": "2015-04-22", "end_date": None, "is_current": 1}]
    assert len(m.groups) == 1 and m.groups[0]["is_current"] == 1  # past role is not a membership
    assert m.minister_posts == [
        {"title": "eurooppa- ja omistajaohjausministeri", "cabinet": "Orpo",
         "start_date": "2023-06-20", "end_date": "2024-07-05"},
        {"title": "opetusministeri", "cabinet": "Orpo", "start_date": "2024-07-05",
         "end_date": None},
    ]


def test_parse_henkilo_historical_skips_empty_shells():
    m = parse_henkilo(AALTONEN)
    assert m.last_name == "Aaltonen"  # leading space stripped
    assert m.current_district_code is None and m.current_group_code is None
    assert m.minister_posts == []
    assert m.mp_ended_date == "1999-03-23"
    assert len(m.terms) == 2
    assert [d["code"] for d in m.districts] == ["vaa03", "vaa03"]
    assert all(d["is_current"] == 0 for d in m.districts)
    assert m.groups == [
        {"code": "sd01", "name": "Sosialidemokraattinen eduskuntaryhmä",
         "start_date": "1975-09-27", "end_date": "1991-03-21", "is_current": 0},
        {"code": "sd01", "name": "Sosialidemokraattinen eduskuntaryhmä",
         "start_date": "1995-03-24", "end_date": "1999-03-23", "is_current": 0},
    ]


def test_parse_henkilo_sparse():
    m = parse_henkilo(DONNER)
    assert m.person_type is None and m.birth_year is None
    assert m.death_date == "2020"
    assert m.terms == m.districts == m.groups == m.minister_posts == []


COLS = ["personId", "lastname", "firstname", "party", "minister", "XmlData", "XmlDataSv",
        "XmlDataFi", "XmlDataEn"]
PAGES = {
    0: {"columnNames": COLS, "hasMore": True, "rowData": [
        ["102", " Aaltonen", "Markus", "", "f", None, "", AALTONEN, ""],
        ["1306", "Adlercreutz", "Anders", "Swedish Parliamentary Group  ", "t", None, "",
         ADLERCREUTZ, ""],
    ]},
    1: {"columnNames": COLS, "hasMore": False, "rowData": [
        ["109", "Donner", "Jörn", "", "f", None, "", DONNER, ""],
        ["999", "Broken", "X", "", "f", None, "", "<Henkilo><oops", ""],
    ]},
}


def _handler(request):
    return httpx.Response(200, json=PAGES[int(request.url.params["page"])])


def test_load_members_idempotent(tmp_path):
    conn = connect(tmp_path / "t.db")
    for _ in range(2):
        with Client(cache_dir=tmp_path / "cache", delay=0,
                    transport=httpx.MockTransport(_handler)) as c:
            stats = load_members(c, conn)
        # two pages, so drawn again until two draws add nothing
        assert stats == {"rows": 4, "distinct": 3, "errors": 1, "draws": 3, "conflicts": 0,
                         "converged": True}

    def count(t):
        return conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]

    assert count("members") == 3
    assert count("member_terms") == 3
    assert count("member_districts") == 3
    assert count("member_groups") == 3
    assert count("member_minister_posts") == 2

    a = conn.execute("SELECT * FROM members WHERE person_id = 1306").fetchone()
    assert a["party"] == "Swedish Parliamentary Group" and a["minister"] == 1
    assert a["source_url"].endswith("columnName=personId&columnValue=1306")
    assert conn.execute("SELECT minister, party FROM members WHERE person_id = 102").fetchone()[:] \
        == (0, None)


def test_load_members_skips_row_without_person_id(tmp_path):
    page = {"columnNames": COLS, "hasMore": False, "rowData": [
        ["", "Donner", "Jörn", "", "f", None, "", DONNER, ""],
        ["1306", "Adlercreutz", "Anders", "", "f", None, "", ADLERCREUTZ, ""],
    ]}
    conn = connect(tmp_path / "t.db")
    with Client(cache_dir=tmp_path / "cache", delay=0,
                transport=httpx.MockTransport(lambda r: httpx.Response(200, json=page))) as c:
        stats = load_members(c, conn)
    assert stats == {"rows": 2, "distinct": 1, "errors": 1, "draws": 1, "conflicts": 0,
                     "converged": True}
    assert [r[0] for r in conn.execute("SELECT person_id FROM members")] == [1306]


def test_load_members_merges_draws(tmp_path):
    # draw 1 repeats Aaltonen on both pages and misses Donner; draw 2 (perPage 99) has him
    def handler(request):
        p = request.url.params
        if p["page"] == "0":
            return httpx.Response(200, json=PAGES[0])
        rows = PAGES[1]["rowData"] if p["perPage"] == "99" else PAGES[0]["rowData"][:1]
        return httpx.Response(200, json={**PAGES[1], "rowData": rows})

    conn = connect(tmp_path / "t.db")
    with Client(cache_dir=tmp_path / "cache", delay=0,
                transport=httpx.MockTransport(handler)) as c:
        stats = load_members(c, conn)
    assert (stats["rows"], stats["distinct"], stats["draws"]) == (4, 3, 4)
    assert sorted(r[0] for r in conn.execute("SELECT person_id FROM members")) == [102, 109, 1306]


def test_cli_load_members_options_after_subcommand(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "Client", functools.partial(
        Client, delay=0, transport=httpx.MockTransport(_handler)))
    db = tmp_path / "x" / "cli.db"
    result = CliRunner().invoke(cli.main, [
        "--cache-dir", str(tmp_path / "cache"), "load", "members", "--db", str(db), "--refresh"])
    assert result.exit_code == 0, result.output
    assert "members: 4 rows, 3 distinct, 1 errors, 3 draws, 0 conflicts → " in result.output
    assert db.exists()
