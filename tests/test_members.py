"""Fixtures are trimmed from real api.eduskunta.fi ``kansanedustaja`` results (2026-11-26)."""

import functools

import httpx
from click.testing import CliRunner

from eduskuntapaatokset import cli
from eduskuntapaatokset.db import connect, upsert
from eduskuntapaatokset.eduskunta_api import EduskuntaApi
from eduskuntapaatokset.members import (
    cabinet_name,
    code,
    iso_date,
    keep_year_precision,
    load_members,
    parse_kansanedustaja,
)
from tests.test_eduskunta_api import dataset_server


def _nimi(fi, en=None):
    return {"fi": fi, "sv": None, "en": en}


R01 = {"nimi": _nimi("Ruotsalainen eduskuntaryhmä", "Swedish Parliamentary Group"),
       "tunnus": "R01~RUOTSALAINEN EDUSKUNTARYHMÄ"}
SD01 = {"nimi": _nimi("Sosialidemokraattinen eduskuntaryhmä",
                      "Social Democratic Parliamentary Group"),
        "tunnus": "SD01~SOSIALIDEMOKRAATTINEN EDUSKUNTARYHMÄ"}
UUS02 = {"nimi": _nimi("Uudenmaan vaalipiiri"), "tunnus": "UUS02"}
VAA03 = {"nimi": _nimi("Vaasan läänin vaalipiiri"), "tunnus": "VAA03"}
NO_MINISTRY = {"fi": None, "sv": None, "en": None}

VIHR01 = {"nimi": _nimi("Vihreä eduskuntaryhmä", "Green Parliamentary Group"),
          "tunnus": "VIHR01~VIHREÄ EDUSKUNTARYHMÄ"}
HEL02 = {"nimi": _nimi("Helsingin vaalipiiri"), "tunnus": "HEL02"}

# Sitting MP: one open group and district, no ministry.
HARJANNE = {
    "henkilonro": "1385", "etunimet": "Atte Erik", "sukunimi": "Harjanne",
    "kutsumanimi": "Atte", "kotikunta": "Helsinki", "syntymavuosi": 1984,
    "kuolemavuosi": None, "syntymapaikka": "Helsinki", "sukupuolikoodi": "Mies",
    "ammatti": _nimi("tutkija, diplomi-insinööri"), "kansanedustajuusPaattynytPvm": None,
    "edustajantoimenTila": "Nykyinen",
    "viimeisinEduskuntaryhma": {**VIHR01, "alkupvm": "2019-04-17", "loppupvm": None},
    "eduskuntaryhmat": [{**VIHR01, "alkupvm": "2019-04-17", "loppupvm": None}],
    "edustajatoimet": [{"alkupvm": "2019-04-17", "loppupvm": None}],
    "vaalipiirit": [{**HEL02, "alkupvm": "2019-04-17", "loppupvm": None}],
    "valtioneuvostonJasenyydet": {"fi": []}, "nykyinenMinisteriys": NO_MINISTRY,
}

# Synthetic sitting MP and minister (shape of a real result): two minister posts, one open-ended.
MINISTER = {
    "henkilonro": "9001", "etunimet": "Testi Erik", "sukunimi": "Ministeri",
    "kutsumanimi": "Testi", "kotikunta": "Espoo", "syntymavuosi": 1970,
    "kuolemavuosi": None, "syntymapaikka": "Helsinki", "sukupuolikoodi": "Mies",
    "ammatti": _nimi("arkkitehti, yrittäjä"), "kansanedustajuusPaattynytPvm": None,
    "edustajantoimenTila": "Nykyinen",
    "viimeisinEduskuntaryhma": {**R01, "alkupvm": "2015-04-22", "loppupvm": None},
    "eduskuntaryhmat": [{**R01, "alkupvm": "2015-04-22", "loppupvm": None}],
    "edustajatoimet": [{"alkupvm": "2015-04-22", "loppupvm": None}],
    "vaalipiirit": [{**UUS02, "alkupvm": "2015-04-22", "loppupvm": None}],
    "valtioneuvostonJasenyydet": {"fi": [
        {"alkupvm": "2023-06-20", "loppupvm": "2024-07-05", "hallitus": "ORPO",
         "nimi": "eurooppa- ja omistajaohjausministeri", "ministeriys": "Ministeri"},
        {"alkupvm": "2024-07-05", "loppupvm": None, "hallitus": "ORPO",
         "nimi": "opetusministeri", "ministeriys": "Ministeri"}]},
    "nykyinenMinisteriys": {"fi": "Ministeri", "sv": "Minister", "en": "Minister"},
}

# Former MP: two terms, two closed spans of one group and district, no ministry.
AALTONEN = {
    "henkilonro": "102", "etunimet": "Markus Sakari", "sukunimi": "Aaltonen",
    "kutsumanimi": "Markus", "kotikunta": None, "syntymavuosi": 1946, "kuolemavuosi": None,
    "syntymapaikka": "Seinäjoki", "sukupuolikoodi": "Mies",
    "ammatti": _nimi("taloustieteiden maisteri"), "kansanedustajuusPaattynytPvm": "1999-03-23",
    "edustajantoimenTila": "Entinen",
    "viimeisinEduskuntaryhma": {**SD01, "alkupvm": "1995-03-24", "loppupvm": "1999-03-23"},
    "eduskuntaryhmat": [{**SD01, "alkupvm": "1975-09-27", "loppupvm": "1991-03-21"},
                        {**SD01, "alkupvm": "1995-03-24", "loppupvm": "1999-03-23"}],
    "edustajatoimet": [{"alkupvm": "1975-09-27", "loppupvm": "1991-03-21"},
                       {"alkupvm": "1995-03-24", "loppupvm": "1999-03-23"}],
    "vaalipiirit": [{**VAA03, "alkupvm": "1975-09-27", "loppupvm": "1991-03-21"},
                    {**VAA03, "alkupvm": "1995-03-24", "loppupvm": "1999-03-23"}],
    "valtioneuvostonJasenyydet": {"fi": []}, "nykyinenMinisteriys": NO_MINISTRY,
}

# Dead former MP with nothing but names and years.
DONNER = {
    "henkilonro": "109", "etunimet": "Jörn Johan", "sukunimi": "Donner", "kutsumanimi": "Jörn",
    "syntymavuosi": 1933, "kuolemavuosi": 2020, "kansanedustajuusPaattynytPvm": "2015-04-21",
    "edustajantoimenTila": "Entinen", "valtioneuvostonJasenyydet": {"fi": []},
    "nykyinenMinisteriys": NO_MINISTRY,
}


def result(k):
    return {"id": k["henkilonro"], "type": "Kansanedustaja", "kansanedustaja": k}


def api(tmp_path, results, count=None):
    return EduskuntaApi(cache_dir=tmp_path / "cache", get_delay=0, post_delay=0, poll_interval=0,
                        transport=httpx.MockTransport(dataset_server(results, count=count)))


def test_codes_dates_and_cabinets_keep_the_stored_form():
    assert code("KOK01~KANSALLISEN KOKOOMUKSEN EDUSKUNTARYHMÄ") == "kok01"
    assert code("VARS02") == "vars02" and code(None) is None
    assert iso_date("2015-04-22") == "2015-04-22" and iso_date(" ") is None
    assert cabinet_name("VANHANEN II") == "Vanhanen II"
    assert cabinet_name("VON FIEANDT") == "von Fieandt"
    assert cabinet_name("CASTREN K.") == "Castren K."
    assert cabinet_name("SIPILÄ") == "Sipilä" and cabinet_name(None) is None


def test_parse_sitting_mp():
    m = parse_kansanedustaja(HARJANNE)
    assert (m.person_id, m.last_name, m.first_name, m.full_first_names) == \
        (1385, "Harjanne", "Atte", "Atte Erik")
    assert (m.profession, m.birth_year, m.death_date, m.mp_ended_date) == \
        ("tutkija, diplomi-insinööri", 1984, None, None)
    assert (m.current_group_code, m.current_group_name) == ("vihr01", "Vihreä eduskuntaryhmä")
    assert (m.current_district_code, m.current_district_name) == ("hel02", "Helsingin vaalipiiri")
    assert m.party == "Green Parliamentary Group" and m.minister == 0
    assert m.minister_posts == []


def test_parse_sitting_minister():
    m = parse_kansanedustaja(MINISTER)
    assert (m.person_id, m.last_name, m.first_name, m.full_first_names) == \
        (9001, "Ministeri", "Testi", "Testi Erik")
    assert (m.current_group_code, m.current_group_name) == ("r01", "Ruotsalainen eduskuntaryhmä")
    assert (m.current_district_code, m.current_district_name) == ("uus02", "Uudenmaan vaalipiiri")
    assert m.party == "Swedish Parliamentary Group" and m.minister == 1
    assert m.minister_posts == [
        {"title": "eurooppa- ja omistajaohjausministeri", "cabinet": "Orpo",
         "start_date": "2023-06-20", "end_date": "2024-07-05"},
        {"title": "opetusministeri", "cabinet": "Orpo", "start_date": "2024-07-05",
         "end_date": None}]


def test_parse_former_mp_has_no_current_party_or_ministry():
    m = parse_kansanedustaja(AALTONEN)
    assert m.party is None and m.minister == 0
    assert m.current_group_code is None and m.current_district_code is None
    assert [g["is_current"] for g in m.groups] == [0, 0]
    assert m.groups[0] == {"code": "sd01", "name": "Sosialidemokraattinen eduskuntaryhmä",
                           "start_date": "1975-09-27", "end_date": "1991-03-21",
                           "is_current": 0}
    assert len(m.terms) == 2 and len(m.districts) == 2 and m.minister_posts == []


def test_parse_sparse():
    m = parse_kansanedustaja(DONNER)
    assert (m.death_date, m.profession, m.home_municipality) == ("2020", None, None)
    assert m.terms == m.districts == m.groups == m.minister_posts == []


def test_load_members_idempotent_and_keeps_unsourced_columns(tmp_path):
    conn = connect(tmp_path / "t.db")
    # from the earlier avoindata load: not in the new API, must survive
    upsert(conn, "members", {"person_id": 102, "last_name": "Aaltonen",
                             "sort_name": "aaltonen markus", "person_type": "Kansanedustaja",
                             "source_url": "x", "loaded_at": "x"}, "person_id")
    results = [result(k) for k in (MINISTER, AALTONEN, DONNER)]
    for _ in range(2):
        with api(tmp_path, results) as a:
            stats = load_members(a, conn)
        assert stats == {"rows": 3, "expected": 3, "duplicates": 0, "stored": 3, "errors": 0,
                         "complete": True}

    def count(t):
        return conn.execute(f"SELECT count(*) FROM {t}").fetchone()[0]

    assert [count(t) for t in ("members", "member_terms", "member_districts", "member_groups",
                               "member_minister_posts")] == [3, 3, 3, 3, 2]
    a = conn.execute("SELECT * FROM members WHERE person_id = 102").fetchone()
    assert (a["sort_name"], a["person_type"], a["mp_ended_date"]) == \
        ("aaltonen markus", "Kansanedustaja", "1999-03-23")
    assert a["source_url"] == "https://api.eduskunta.fi/api/v1/kansanedustajat/102"
    new = conn.execute("SELECT sort_name, person_type FROM members WHERE person_id = 9001")
    assert new.fetchone()[:] == (None, None)


def test_keep_year_precision():
    post = {"title": "työvoimaministeri", "cabinet": "Sorsa IV",
            "start_date": "1983-01-01", "end_date": "1987-12-31"}
    year_only = {**post, "start_date": "1983", "end_date": "1987"}
    assert keep_year_precision(post, [year_only]) == year_only
    assert keep_year_precision(post, []) == post  # nothing stored: the API's dates
    assert keep_year_precision(post, [post]) == post  # genuine 1 Jan–31 Dec
    other = {**year_only, "cabinet": "Sorsa III"}
    assert keep_year_precision(post, [other]) == post
    assert keep_year_precision({**post, "end_date": "1987-06-30"}, [year_only])["end_date"] \
        == "1987-06-30"


def test_load_members_stores_nothing_when_short(tmp_path):
    conn = connect(tmp_path / "t.db")
    with api(tmp_path, [result(HARJANNE)], count=2) as a:
        stats = load_members(a, conn)
    assert (stats["complete"], stats["stored"]) == (False, 0)
    assert conn.execute("SELECT count(*) FROM members").fetchone()[0] == 0


def test_reload_keeps_stored_year_only_minister_dates(tmp_path):
    conn = connect(tmp_path / "t.db")
    widened = {**AALTONEN, "valtioneuvostonJasenyydet": {"fi": [
        {"alkupvm": "1983-01-01", "loppupvm": "1987-12-31", "hallitus": "SORSA IV",
         "nimi": "työvoimaministeri"},
        {"alkupvm": "1991-01-01", "loppupvm": "1991-12-31", "hallitus": "AHO",
         "nimi": "x-ministeri"}]}}  # no stored row: kept as given
    upsert(conn, "members", {"person_id": 102, "last_name": "Aaltonen", "source_url": "x",
                             "loaded_at": "x"}, "person_id")
    conn.execute("INSERT INTO member_minister_posts VALUES (102, 'työvoimaministeri', "
                 "'Sorsa IV', '1983', '1987')")
    conn.commit()
    with api(tmp_path, [result(widened)]) as a:
        load_members(a, conn)
    rows = conn.execute("SELECT title, start_date, end_date FROM member_minister_posts "
                        "ORDER BY title").fetchall()
    assert [tuple(r) for r in rows] == [("työvoimaministeri", "1983", "1987"),
                                        ("x-ministeri", "1991-01-01", "1991-12-31")]


def test_load_members_skips_a_second_result_for_the_same_person(tmp_path):
    conn = connect(tmp_path / "t.db")
    twin = {**result(HARJANNE), "id": "1385-b"}
    with api(tmp_path, [result(HARJANNE), twin]) as a:
        stats = load_members(a, conn)
    assert (stats["stored"], stats["errors"]) == (1, 1)


def test_load_members_skips_unusable_result(tmp_path):
    conn = connect(tmp_path / "t.db")
    bad = {"id": "999", "type": "Kansanedustaja", "kansanedustaja": {"sukunimi": "X"}}
    with api(tmp_path, [bad, result(HARJANNE)]) as a:
        stats = load_members(a, conn)
    assert (stats["stored"], stats["errors"]) == (1, 1)
    assert [r[0] for r in conn.execute("SELECT person_id FROM members")] == [1385]


def test_cli_load_members_options_after_subcommand(tmp_path, monkeypatch):
    monkeypatch.setattr(cli, "EduskuntaApi", functools.partial(
        EduskuntaApi, get_delay=0, post_delay=0, poll_interval=0,
        transport=httpx.MockTransport(dataset_server([result(HARJANNE)]))))
    db = tmp_path / "x" / "cli.db"
    out = CliRunner().invoke(cli.main, [
        "--cache-dir", str(tmp_path / "cache"), "load", "members", "--db", str(db), "--refresh"])
    assert out.exit_code == 0, out.output
    assert "members: 1 stored of 1 rows (1 expected, 0 duplicates), 0 errors → " in out.output
    assert db.exists()
