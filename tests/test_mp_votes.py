"""MP and document rows modelled on real vote 36091 (fetched 2026-10-07): 168 Jaa, 20 Ei, 0 Tyhjää,
11 Poissa, two pages of MP rows, one document."""

from collections import Counter

import httpx
from test_votes import COLS, FI_2015

from eduskuntapaatokset.api import Client
from eduskuntapaatokset.db import connect, upsert
from eduskuntapaatokset.mp_votes import load_mp_votes, mp_votes_report
from eduskuntapaatokset.votes import vote_row

MP_COLS = ["EdustajaId", "AanestysId", "EdustajaEtunimi", "EdustajaSukunimi",
           "EdustajaHenkiloNumero", "EdustajaRyhmaLyhenne", "EdustajaAanestys", "Imported"]
DOC_COLS = ["AsiakirjaId", "AanestysId", "Asiakirja", "AsiakirjaUrl", "Imported"]
REAL = [["7280166", "36091", "Touko", "Aalto", "1346", "vihr      ", "Jaa                 ", "t"],
        ["7280167", "36091", "Anders", "Adlercreutz", "1306", "r         ", "Ei                  ", "t"],
        ["7280168", "36091", "Outi", "Alanko-Kahiluoto", "914", "vihr      ", "Jaa  ", "t"]]
DOC = ["5870214", "36091", "VaVM 1/2015", "/valtiopaivaasiakirjat/VaVM+1/2015", "t"]


def mp_rows(vote_id="36091", jaa=168, ei=20, poissa=11):
    rows = [list(r) for r in REAL]
    choices = ["Jaa"] * (jaa - 2) + ["Ei"] * (ei - 1) + ["Poissa"] * poissa
    for n, choice in enumerate(choices):
        rows.append([str(7280169 + n), vote_id, "X", f"Y{n}", str(2000 + n), "sd", choice, "t"])
    offset = int(vote_id) - 36091  # EdustajaId is unique across votes
    for r in rows:
        r[0], r[1] = str(int(r[0]) + offset * 1000), vote_id
    return rows


def handler_for(mp: dict[str, list], docs: dict[str, list], failing=(), overlap=0,
                short=0):
    """Serve *mp*/*docs* rows per AanestysId, 100 per page; *overlap* repeats rows across pages.

    The first *short* fetches of a vote's MP rows behave like the real API on a bad draw: page 1
    repeats 50 rows of page 0, so only 149 of the vote's 199 rows come back.
    """
    fetches = Counter()

    def handler(request):
        p = request.url.params
        vote_id = p["columnValue"]
        if vote_id in failing:
            return httpx.Response(500)
        if "Edustaja" in request.url.path:
            rows, page, pp = mp.get(vote_id, []), int(p["page"]), int(p["perPage"])
            fetches[vote_id] += page == 0
            if fetches[vote_id] <= short:
                chunk = rows[:pp] if page == 0 else rows[pp - 50:149]
                return httpx.Response(200, json={"columnNames": MP_COLS, "rowData": chunk,
                                                 "hasMore": page == 0})
            start = max(page * pp - overlap * page, 0)
            chunk = rows[start:start + pp]
            return httpx.Response(200, json={"columnNames": MP_COLS, "rowData": chunk,
                                             "hasMore": start + pp < len(rows)})
        return httpx.Response(200, json={"columnNames": DOC_COLS, "rowData": docs.get(vote_id, []),
                                         "hasMore": False})
    return handler


def setup(tmp_path, vote_ids=("36091",)):
    conn = connect(tmp_path / "t.db")
    for vid in vote_ids:
        row = vote_row(dict(zip(COLS, FI_2015)), "t")
        upsert(conn, "votes", {**row, "vote_id": int(vid), "vote_number": int(vid)}, "vote_id")
    for pid in [1346, 1306, 914, *range(2000, 2200)]:
        conn.execute("INSERT INTO members (person_id, last_name, source_url, loaded_at) "
                     "VALUES (?, 'x', 'u', 't')", (pid,))
    conn.commit()
    return conn


def client(tmp_path, handler):
    return Client(cache_dir=tmp_path / "c", delay=0, retry_backoff=(),
                  transport=httpx.MockTransport(handler))


def test_load_pages_checks_counts_and_resumes(tmp_path):
    conn = setup(tmp_path)
    requests = []
    inner = handler_for({"36091": mp_rows()}, {"36091": [DOC]})

    def handler(request):
        requests.append(request)
        return inner(request)

    with client(tmp_path, handler) as c:
        stats = load_mp_votes(c, conn)
        assert stats == {"votes": 1, "mp_rows": 199, "documents": 1, "refetched": 0,
                         "mismatches": 0, "noted": 0, "failed": []}
        assert len(requests) == 3  # two MP pages, one document page
        assert load_mp_votes(c, conn)["votes"] == 0  # resumed: nothing pending
    assert len(requests) == 3
    assert tuple(conn.execute("SELECT person_id, group_code, choice, last_name FROM mp_votes "
                              "WHERE row_id = 7280167").fetchone()) == (1306, "r", "Ei",
                                                                        "Adlercreutz")
    assert [tuple(r) for r in conn.execute("SELECT choice, count(*) FROM mp_votes GROUP BY choice "
                                           "ORDER BY choice")] == [("Ei", 20), ("Jaa", 168),
                                                                   ("Poissa", 11)]
    assert tuple(conn.execute("SELECT document, document_url FROM vote_documents").fetchone()) == (
        "VaVM 1/2015", "https://www.eduskunta.fi/valtiopaivaasiakirjat/VaVM+1/2015")
    assert tuple(conn.execute("SELECT counts_match, check_note FROM mp_vote_loads").fetchone()) == (
        1, None)
    report = mp_votes_report(conn)
    assert (report["loaded"], report["remaining"], report["unknown_persons"]) == (1, 0, [])


def test_mismatch_and_anomalies_are_stored_and_noted(tmp_path):
    conn = setup(tmp_path)
    rows = mp_rows(jaa=167, ei=21)
    rows[5][6] = "Tyhjä"            # not one of the four values
    rows[6][4] = ""                 # no person id
    rows[7][4] = rows[8][4]         # same person twice
    rows[9][4] = "99999"            # not in members
    with client(tmp_path, handler_for({"36091": rows}, {}, overlap=3)) as c:
        stats = load_mp_votes(c, conn)
    assert stats["mismatches"] == 1 and stats["failed"] == []
    match, note = conn.execute("SELECT counts_match, check_note FROM mp_vote_loads").fetchone()
    assert match == 0
    assert note == ("jaa rows 166 vote 168; ei rows 21 vote 20; unknown_choice 'Tyhjä'×1; "
                    "missing_person_id 1; duplicate_person_id 2005")  # page overlap is not noted
    assert conn.execute("SELECT count(*) FROM mp_votes").fetchone()[0] == 199  # nothing dropped
    assert conn.execute("SELECT choice FROM mp_votes WHERE row_id = ?",
                        (int(rows[5][0]),)).fetchone()[0] == "Tyhjä"
    report = mp_votes_report(conn)
    assert report["no_documents"] == 1
    assert report["missing_person_rows"] == 1
    assert [tuple(r) for r in report["unknown_persons"]] == [(99999, "X", "Y6", 1)]
    assert report["mismatches"][0]["vote_id"] == 36091


def test_incomplete_fetch_is_refetched_until_complete(tmp_path):
    conn = setup(tmp_path)
    inner = handler_for({"36091": mp_rows()}, {"36091": [DOC]}, short=1)
    first_pages = []

    def handler(request):
        if "Edustaja" in request.url.path and request.url.params["page"] == "0":
            first_pages.append(request.url.params["perPage"])
        return inner(request)

    with client(tmp_path, handler) as c:
        stats = load_mp_votes(c, conn)
    assert stats["refetched"] == 1 and stats["mismatches"] == 0
    assert first_pages == ["100", "99"]  # a new URL, so CloudFront cannot serve the same draw
    assert tuple(conn.execute("SELECT mp_rows, fetch_attempts, counts_match, check_note "
                              "FROM mp_vote_loads").fetchone()) == (199, 2, 1, None)
    assert mp_votes_report(conn)["refetched"] == 1


def test_refetch_stops_when_nothing_new_and_reports_shortfall(tmp_path):
    conn = setup(tmp_path)
    with client(tmp_path, handler_for({"36091": mp_rows()}, {}, short=99)) as c:
        stats = load_mp_votes(c, conn)
    assert stats["failed"] == [] and stats["mismatches"] == 1
    row = conn.execute("SELECT mp_rows, fetch_attempts, counts_match, check_note "
                       "FROM mp_vote_loads").fetchone()
    assert tuple(row) == (149, 3, 0, "jaa rows 148 vote 168; ei rows 1 vote 20; "
                                     "poissa rows 0 vote 11")
    assert conn.execute("SELECT count(*) FROM mp_votes").fetchone()[0] == 149


def test_failing_vote_is_skipped_unmarked_and_retried_later(tmp_path):
    conn = setup(tmp_path, vote_ids=("36091", "36093"))
    data = {"36091": mp_rows(), "36093": mp_rows("36093")}
    with client(tmp_path, handler_for(data, {}, failing={"36091"})) as c:
        stats = load_mp_votes(c, conn)
    assert stats["failed"] == [36091] and stats["votes"] == 1
    assert conn.execute("SELECT count(*) FROM mp_votes WHERE vote_id = 36091").fetchone()[0] == 0
    assert mp_votes_report(conn)["remaining"] == 1
    with client(tmp_path, handler_for(data, {})) as c:
        assert load_mp_votes(c, conn)["votes"] == 1
    assert mp_votes_report(conn)["remaining"] == 0


def test_explicit_vote_ids_reload(tmp_path):
    conn = setup(tmp_path)
    with client(tmp_path, handler_for({"36091": mp_rows()}, {"36091": [DOC]})) as c:
        load_mp_votes(c, conn)
        assert load_mp_votes(c, conn, vote_ids=[36091])["votes"] == 1
    assert conn.execute("SELECT count(*) FROM mp_votes").fetchone()[0] == 199
