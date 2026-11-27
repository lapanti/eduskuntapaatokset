import json

import httpx
import pytest

from eduskuntapaatokset.api_votes import derived_vote_id, load_api_votes, matter_url, store_api_vote
from eduskuntapaatokset.db import connect, insert_many, upsert
from eduskuntapaatokset.eduskunta_api import EduskuntaApi, all_of, current_year, exact, stale
from eduskuntapaatokset.questions import question_row
from eduskuntapaatokset.reconcile import reconcile
from eduskuntapaatokset.speeches import local_date, speech_row


def mp(pid, choice, group="vihr"):
    return {"henkilonumero": str(pid), "etunimi": "A", "sukunimi": f"P{pid}",
            "kayttaytyminen": {"fi": choice, "sv": "x"}, "edkryhmalyhenne": {"fi": group}}


def api_vote(year=2026, session=94, number=5, mps=None, annulled=False):
    mps = mps if mps is not None else [mp(1, "Jaa"), mp(2, "Ei"), mp(3, "Poissa")]
    tally = {c: sum(m["kayttaytyminen"]["fi"] == k for m in mps)
             for c, k in (("jaa", "Jaa"), ("ei", "Ei"), ("tyhjia", "Tyhjää"), ("poissa", "Poissa"))}
    return {
        "id": f"{year}-{session}-{number}", "istuntovpvuosi": str(year),
        "istuntonumero": str(session), "aanestysnumero": str(number),
        "aanestysalkuaika": f"{year}-10-07T14:08:36.551+03:00", "aanestysmitatoity": annulled,
        "aanestysotsikko": {"fi": "Lakiehdotusten hyväksyminen JAA / hylkääminen EI"},
        "kohta": {"otsikko": {"fi": "HE"}, "kasittelyvaihenimi": {"fi": "Toinen käsittely"},
                  "asiakirjat": {"paaasiakirjaEduskuntatunnus": {"fi": "HE 132/2026 vp"}}},
        "aanestystapahtumat": mps,
        "aanestystulos": {**tally, "yhteensa": len(mps)},
        "eduskuntaryhmaJakaumat": [{"nimi": {"fi": "Sininen"}, "jaa": 1, "ei": 0, "tyhjia": 0,
                                    "poissa": 0, "yhteensa": 1},
                                   {"nimi": {"fi": "Sininen"}, "jaa": 0, "ei": 1, "tyhjia": 0,
                                    "poissa": 0, "yhteensa": 1}],
        "hallitusoppositioJakaumat": [], "vaalipiiriJakaumat": [],
    }


def dataset_server(results, count=None, calls=None):
    """Fake api.eduskunta.fi: /search/count, /search/dataset job, status, S3 result."""
    ndjson = "\n".join(json.dumps(r) for r in results).encode()

    def handler(request):
        path = request.url.path
        if calls is not None:
            calls.append((request.method, path))
        if path.endswith("/search/count"):
            return httpx.Response(200, json={"count": len(results) if count is None else count})
        if path.endswith("/search/dataset"):
            return httpx.Response(202, json={"jobId": "j1"})
        if "/search/dataset/status/" in path:
            return httpx.Response(200, json={"jobId": "j1", "status": "COMPLETED",
                                             "progressPercent": 100,
                                             "resultUrl": "https://s3.example/r.ndjson?sig=x"})
        if request.url.host == "s3.example":
            return httpx.Response(200, content=ndjson)
        return httpx.Response(404, json={"message": "No matches for given id"})
    return handler


def mock_api(tmp_path, handler):
    return EduskuntaApi(cache_dir=tmp_path, get_delay=0, post_delay=0, poll_interval=0,
                        transport=httpx.MockTransport(handler))


def test_dataset_checks_count_and_caches(tmp_path):
    rows = [{"id": "a", "x": 1}, {"id": "b", "x": 2}, {"id": "a", "x": 3}]
    calls = []
    with mock_api(tmp_path, dataset_server(rows, count=3, calls=calls)) as api:
        ds = api.dataset("aanestys", exact("istuntovpvuosi", "2026"), sort=[])
        assert (len(ds.rows), ds.expected, ds.duplicates, ds.complete) == (2, 3, 1, False)
        assert ds.rows["a"]["x"] == 3
        n = len(calls)
        again = api.dataset("aanestys", exact("istuntovpvuosi", "2026"), sort=[])
        assert again.from_cache and len(calls) == n and again.expected == 3
    # the signed result URL is not written to the cache
    assert not any("sig=x" in p.read_text(errors="ignore")
                   for p in tmp_path.rglob("*.json"))


def test_vote_404_is_none(tmp_path):
    with mock_api(tmp_path, dataset_server([])) as api:
        assert api.vote("2025-130-1") is None


def test_expression_helpers():
    assert all_of(exact("a", "1"), None) == {"property": "a", "stringValue": "1"}
    assert all_of(exact("a", "1"), exact("b", "2")) == {"and": [
        {"property": "a", "stringValue": "1"}, {"property": "b", "stringValue": "2"}]}


def test_new_vote_gets_derived_id_and_rows(tmp_path):
    conn = connect(tmp_path / "t.db")
    assert store_api_vote(conn, api_vote(), "t") == "new"
    v = conn.execute("SELECT * FROM votes").fetchone()
    assert v["vote_id"] == derived_vote_id(2026, 94, 5) == 2026094005
    assert (v["vote_key"], v["source"], v["session_date"], v["matter_url"]) == (
        "2026-94-5", "api", "2026-10-07", "https://www.eduskunta.fi/valtiopaivaasiat/HE+132/2026")
    assert (v["title_jaa_label"], v["title_ei_label"]) == ("Lakiehdotusten hyväksyminen",
                                                          "hylkääminen")
    assert conn.execute("SELECT count(*) FROM mp_votes").fetchone()[0] == 3
    load = conn.execute("SELECT * FROM mp_vote_loads").fetchone()
    assert (load["counts_match"], load["source"]) == (1, "api")
    # duplicate group names are kept apart by position
    assert conn.execute("SELECT count(*) FROM vote_tallies").fetchone()[0] == 2
    # direction columns survive a reload
    conn.execute("UPDATE votes SET jaa_label = 'X'")
    assert store_api_vote(conn, api_vote(), "t2") == "updated"
    assert conn.execute("SELECT jaa_label FROM votes").fetchone()[0] == "X"
    assert conn.execute("SELECT count(*) FROM mp_votes").fetchone()[0] == 3


def avoindata_vote(conn, vote_id=56890, language="fi", with_mp=True):
    upsert(conn, "votes", {"vote_id": vote_id, "language": language, "session_year": 2026,
                           "session_number": 94, "vote_number": 5, "title": "old",
                           "jaa": 1, "ei": 1, "tyhjia": 0, "poissa": 1, "total": 3,
                           "annulled": 0, "matter": "HE 132/2026 vp",
                           "started_at": "2026-10-07 11:08:36", "session_date": "2026-10-07",
                           "source_url": "u", "loaded_at": "t"}, "vote_id")
    if with_mp:
        insert_many(conn, "mp_votes", [
            {"row_id": 10 + p, "vote_id": vote_id, "person_id": p, "group_code": "vihr",
             "choice": c} for p, c in ((1, "Jaa"), (2, "Ei"), (3, "Poissa"))])
        upsert(conn, "mp_vote_loads", {"vote_id": vote_id, "mp_rows": 3, "document_rows": 0,
                                       "fetch_attempts": 1, "counts_match": 1,
                                       "loaded_at": "t"}, "vote_id")


def test_avoindata_vote_is_kept_and_keyed(tmp_path):
    conn = connect(tmp_path / "t.db")
    avoindata_vote(conn)
    assert store_api_vote(conn, api_vote(mps=[mp(1, "Ei"), mp(2, "Ei"), mp(3, "Poissa")]),
                          "t") == "kept"
    v = conn.execute("SELECT * FROM votes").fetchone()
    assert (v["vote_id"], v["vote_key"], v["source"], v["title"]) == (56890, "2026-94-5",
                                                                      "avoindata", "old")
    assert conn.execute("SELECT choice FROM mp_votes WHERE person_id = 1").fetchone()[0] == "Jaa"
    assert conn.execute("SELECT count(*) FROM vote_tallies").fetchone()[0] == 2


def test_avoindata_vote_without_mp_rows_is_filled(tmp_path):
    conn = connect(tmp_path / "t.db")
    avoindata_vote(conn, vote_id=43904, language="sv", with_mp=False)
    assert store_api_vote(conn, api_vote(), "t") == "filled"
    load = conn.execute("SELECT * FROM mp_vote_loads").fetchone()
    assert (load["vote_id"], load["source"], load["check_note"]) == (43904, "api",
                                                                      "mp_rows_from_api")


def test_load_api_votes_reports_incomplete(tmp_path):
    conn = connect(tmp_path / "t.db")
    with mock_api(tmp_path, dataset_server([{"id": "2026-94-5", "aanestys": api_vote()}],
                                           count=2)) as api:
        stats = load_api_votes(api, conn, first_year=2026, last_year=2026)
    assert stats["new"] == 1 and stats["incomplete"] == ["2026: 1 of 2, 0 duplicates"]


def test_reconcile_finds_differences(tmp_path):
    conn = connect(tmp_path / "t.db")
    avoindata_vote(conn)
    votes = [api_vote(mps=[mp(1, "Ei"), mp(2, "Ei"), mp(3, "Poissa", "kesk")]),
             api_vote(number=6, annulled=True),
             api_vote(number=7) | {"aanestysalkuaika": "2026-11-25T14:00:00+02:00"}]
    r = reconcile(conn, votes)
    assert r["matched"] == 1 and r["api_after_snapshot"] == 1
    assert [x["vote_key"] for x in r["lists"]["api_only"]] == ["2026-94-6"]
    assert r["lists"]["mp_differs"][0]["choice_differs"] == [[1, "Jaa", "Ei"]]
    assert r["lists"]["totals_differ"][0]["jaa"] == [1, 0]
    assert r["counts"]["started_at_utc"] == 1
    assert r["counts"]["mp_group_code_rows_differ"] == 1
    assert r["lists"]["title_differs"][0]["avoindata"] == "old"


def test_speech_row_local_date_and_person():
    p = {"id": "PUH 114/2026/11/1/11", "tunnus": {"fi": "PTK 114/2026 vp"},
         "valtiopaivavuosi": "2026", "taysistuntonumero": "114",
         "puheenvuorotyyppikoodi": "R", "puheenvuorotyyppinimi": "Ryhmäpuheenvuoro",
         "asia": {"fi": {"eduskuntatunnus": "VK 7/2026 vp", "nimeketeksti": "Välikysymys"}},
         "poytakirjanasiankohta": {"fi": {"kohtanumero": "11", "nimeketeksti": "V"}},
         "puhuja": {"henkilonro": "1328", "etunimi": "H", "sukunimi": "K", "lisatieto": "liik",
                    "eduskuntaryhma_tunnus": "LIIK01~X"},
         "aloitushetki": "2026-11-18T22:29:39+00:00", "puheenvuoro": "Kiitos"}
    r = speech_row(p, "t")
    assert (r["person_id"], r["type_code"], r["matter"], r["item_number"]) == (1328, "R",
                                                                                "VK 7/2026 vp", "11")
    assert r["session_date"] == "2026-11-19"  # 00:29 in Helsinki
    assert r["minutes_url"] == "https://www.eduskunta.fi/valtiopaivaasiakirjat/PTK+114/2026"
    assert r["source_url"].startswith("https://api.eduskunta.fi/api/v1/search?q=")
    assert speech_row({"id": "x"}, "t")["person_id"] is None
    assert local_date(None) is None


def test_question_row():
    m = {"eduskuntatunnus": {"fi": "KK 509/2026 vp"}, "valtiopaivavuosi": {"fi": "2026"},
         "jarjestysnumero": 509, "nimeke": {"fi": "Kirjallinen kysymys x"},
         "laadintapvm": {"fi": "2026-11-25"}, "tila": {"fi": "Vireillä"},
         "muidenAllekirjoittajienLkm": {"fi": "3"},
         "ensimmainenAllekirjoittaja": {"fi": [{"henkilonro": "1379", "etunimi": "M",
                                                "sukunimi": "L", "eduskuntaryhma": "kok"}]},
         "kasittelynAsiakirjat": {"fi": [[{"asiakirjatyyppikoodi": "KK"}],
                                         [{"asiakirjatyyppikoodi": "KKV",
                                           "eduskuntatunnus": "KKV 509/2026 vp",
                                           "laadintapvm": "2026-12-20"},
                                          {"asiakirjatyyppikoodi": "SSS"}]]},
         "kasittelyt": {"fi": [{"toimenpideToimijat": [
             {"rooli": "Ensimmäinen allekirjoittaja", "henkilo": {"henkilonro": "1379"}}]},
             {"toimenpideToimijat": [{"rooli": "Vastannut ministeri",
                                      "henkilo": {"henkilonro": "778", "asema": "ministeri"}}]}]}}
    r = question_row(m, "t")
    assert (r["question_id"], r["year"], r["person_id"], r["other_signers"]) == (
        "KK 509/2026 vp", 2026, 1379, 3)
    assert (r["answer_id"], r["answer_date"], r["first_signers"]) == ("KKV 509/2026 vp",
                                                                      "2026-12-20", 1)
    assert (r["answered_by"], r["answered_by_title"]) == (778, "ministeri")
    assert r["matter_url"] == matter_url("KK 509/2026 vp")
    assert r["source_url"].endswith("/valtiopaivaasiat/KK%20509%2F2026%20vp")


def test_migrate_adds_columns_to_old_database(tmp_path):
    import sqlite3
    path = tmp_path / "old.db"
    old = sqlite3.connect(path)
    old.execute("CREATE TABLE votes (vote_id INTEGER PRIMARY KEY, language TEXT NOT NULL, "
                "session_year INTEGER NOT NULL, session_number INTEGER NOT NULL, "
                "vote_number INTEGER NOT NULL, source_url TEXT NOT NULL, loaded_at TEXT NOT NULL)")
    old.execute("INSERT INTO votes VALUES (1, 'fi', 2015, 1, 1, 'u', 't')")
    old.commit()
    old.close()
    conn = connect(path)
    assert tuple(conn.execute("SELECT source, vote_key FROM votes").fetchone()) == (
        "avoindata", None)


def test_kept_vote_flags_api_differences_once(tmp_path):
    conn = connect(tmp_path / "t.db")
    avoindata_vote(conn)
    conn.execute("UPDATE mp_vote_loads SET check_note = 'documents_paged'")
    changed = api_vote(mps=[mp(1, "Ei"), mp(2, "Ei"), mp(3, "Poissa")], annulled=True)
    for _ in range(2):  # a reload replaces the flag, never stacks it
        store_api_vote(conn, changed, "t")
    note = conn.execute("SELECT check_note FROM mp_vote_loads").fetchone()[0]
    assert note == ("documents_paged; api_differs: annulled 0→1, jaa 1→0, ei 1→2, "
                    "person 1 Jaa→Ei")
    store_api_vote(conn, api_vote(), "t")  # agrees again: flag removed
    assert conn.execute("SELECT check_note FROM mp_vote_loads").fetchone()[0] == "documents_paged"


def test_avoindata_load_never_replaces_api_vote(tmp_path):
    from eduskuntapaatokset.votes import load_votes
    conn = connect(tmp_path / "t.db")
    store_api_vote(conn, api_vote(), "t")

    class FakeClient:
        def complete_rows(self, *a, **k):
            from eduskuntapaatokset.api import Draws
            d = Draws("AanestysId")
            d.add([{"AanestysId": "56890", "KieliId": "1", "IstuntoVPVuosi": "2026",
                    "IstuntoNumero": "94", "AanestysNumero": "5"}])
            d.stop = "single_page"
            return d

    load_votes(FakeClient(), conn, first_year=2026, last_year=2026)
    assert [tuple(r) for r in conn.execute("SELECT vote_id, source FROM votes")] == [
        (2026094005, "api")]
    assert conn.execute("SELECT count(*) FROM mp_votes").fetchone()[0] == 3


@pytest.mark.parametrize("matter,url", [("HE 9/2015 vp", "HE+9/2015"), (None, None)])
def test_matter_url(matter, url):
    assert matter_url(matter) == (f"https://www.eduskunta.fi/valtiopaivaasiat/{url}"
                                  if url else None)


def test_stale_refetches_the_current_year_only():
    y = current_year()
    assert stale(y, False) and stale(y + 1, False)
    assert not stale(y - 1, False) and not stale(None, False)
    assert stale(y - 1, True)
