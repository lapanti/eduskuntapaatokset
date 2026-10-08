import random

import httpx
import pytest

from eduskuntapaatokset.api import Client

COLS = ["AanestysId", "IstuntoVPVuosi", "Otsikko"]


def table(n, year="2024"):
    return [[str(1000 + i), year, f"title {i}  "] for i in range(n)]


def random_pages(rows, seen=None, hit=lambda params: False):
    """Serve *rows* like the real API: once a result spans pages, each page is a random selection
    of the whole result (seeded per URL, so the same URL returns the same draw, as CloudFront)."""

    def handler(request):
        p = request.url.params
        if seen is not None:
            seen.append((p["perPage"], p["page"]))
        pp, page = int(p["perPage"]), int(p["page"])
        if len(rows) <= pp:
            chunk = rows
        else:
            rng = random.Random(f"{pp}/{page}")
            chunk = rng.sample(rows, min(pp, len(rows) - page * pp))
        headers = {"x-cache": "Hit from cloudfront" if hit(p) else "Miss from cloudfront"}
        return httpx.Response(200, headers=headers, json={
            "columnNames": COLS, "rowData": chunk, "pkName": "AanestysId",
            "hasMore": (page + 1) * pp < len(rows)})
    return handler


def mock_client(tmp_path, handler):
    return Client(cache_dir=tmp_path, delay=0, transport=httpx.MockTransport(handler))


def test_complete_rows_merges_draws_until_two_add_nothing(tmp_path):
    rows, seen = table(450), []
    with mock_client(tmp_path, random_pages(rows, seen)) as c:
        d = c.complete_rows("SaliDBAanestys", key="AanestysId", column="IstuntoVPVuosi",
                            value="2024")
    assert sorted(d.rows) == sorted(r[0] for r in rows)
    assert d.rows["1000"]["Otsikko"] == "title 0"  # stripped
    assert d.stop == "idle" and d.converged
    assert d.draws > 3 and d.new_per_draw[-2:] == [0, 0] and all(d.new_per_draw[:-2])
    assert d.pages == 5 and not d.foreign and not d.conflicts
    per_page = sorted({int(pp) for pp, _ in seen}, reverse=True)
    assert per_page == list(range(100, 100 - d.draws, -1))  # one new URL per draw


def test_complete_rows_stops_at_target_and_bypasses_local_cache(tmp_path):
    rows, seen = table(199), []
    with mock_client(tmp_path, random_pages(rows, seen)) as c:
        d = c.complete_rows("T", key="AanestysId", target=199)
        assert d.stop == "target" and len(d.rows) == 199
        n = len(seen)
        again = c.complete_rows("T", key="AanestysId", target=199)
    # the rerun reads draw 1 from the local cache and refetches the rest
    assert again.draws == d.draws and len(seen) - n == n - d.pages


def test_complete_rows_single_page_is_one_draw(tmp_path):
    with mock_client(tmp_path, random_pages(table(40))) as c:
        d = c.complete_rows("T", key="AanestysId")
    assert (d.stop, d.draws, len(d.rows)) == ("single_page", 1, 40)


def test_complete_rows_cap_is_not_converged(tmp_path):
    with mock_client(tmp_path, random_pages(table(2000))) as c:
        d = c.complete_rows("T", key="AanestysId", max_draws=2)
    assert d.stop == "max_draws" and not d.converged and d.draws == 2 and len(d.rows) < 2000


def test_complete_rows_cloudfront_replay_is_not_idle(tmp_path):
    rows = table(250)
    # draws 3 and 4 come from CloudFront's cache: adding nothing there must not end the crawl
    def replay(params):
        return params["perPage"] in ("98", "97")

    with mock_client(tmp_path, random_pages(rows, hit=replay)) as c:
        d = c.complete_rows("T", key="AanestysId")
    assert d.replayed == 2 and d.stop == "idle" and len(d.rows) == 250


def test_complete_rows_counts_foreign_rows_and_conflicts(tmp_path):
    rows = table(150)

    def handler(request):
        pp, page = int(request.url.params["perPage"]), int(request.url.params["page"])
        chunk = [list(r) for r in (rows[:pp] if page == 0 else rows[pp:])]
        if pp <= 99 and page == 0:
            chunk[0][2] = "changed"  # row 1000 changed at the source after draw 1
        if page == 1:
            chunk.append(["5", "2023", "other year"])  # the filter let another year through
        return httpx.Response(200, json={"columnNames": COLS, "rowData": chunk,
                                         "hasMore": page == 0})

    with mock_client(tmp_path, handler) as c:
        d = c.complete_rows("T", key="AanestysId", column="IstuntoVPVuosi", value="2024")
    assert d.foreign == {"5"} and "5" not in d.rows
    assert d.conflicts == {"1000"} and d.rows["1000"]["Otsikko"] == "changed"  # latest kept
    assert (len(d.rows), d.new_per_draw, d.stop) == (150, [150, 0, 0], "idle")


def test_draw_checks_primary_key(tmp_path):
    with (mock_client(tmp_path, random_pages(table(3))) as c,
          pytest.raises(ValueError, match="primary key")):
        c.draw("T", 1, key="personId")


def test_rows_pages_and_strips(tmp_path):
    pages = {
        0: {"columnNames": ["AanestysId", "EdustajaAanestys"], "rowData": [["1", "Jaa   "], ["2", "Ei "]], "hasMore": True},
        1: {"columnNames": ["AanestysId", "EdustajaAanestys"], "rowData": [["3", "Poissa"]], "hasMore": False},
    }
    seen = []

    def handler(request):
        seen.append(dict(request.url.params))
        return httpx.Response(200, json=pages[int(request.url.params["page"])])

    with Client(cache_dir=tmp_path, delay=0, transport=httpx.MockTransport(handler)) as c:
        rows = list(c.rows("SaliDBAanestysEdustaja", column="AanestysId", value="1", per_page=2))
    assert rows == [
        {"AanestysId": "1", "EdustajaAanestys": "Jaa"},
        {"AanestysId": "2", "EdustajaAanestys": "Ei"},
        {"AanestysId": "3", "EdustajaAanestys": "Poissa"},
    ]
    assert seen[0] == {"perPage": "2", "page": "0", "columnName": "AanestysId", "columnValue": "1"}
    assert len(seen) == 2
    # second call is served from cache
    with Client(cache_dir=tmp_path, delay=0, transport=httpx.MockTransport(handler)) as c:
        list(c.rows("SaliDBAanestysEdustaja", column="AanestysId", value="1", per_page=2))
    assert len(seen) == 2


def test_get_json_retries_transient_errors(tmp_path):
    calls = []

    def handler(request):
        calls.append(1)
        if len(calls) == 1:
            return httpx.Response(503)
        if len(calls) == 2:
            raise httpx.ReadTimeout("slow", request=request)
        return httpx.Response(200, json={"ok": True})

    with Client(cache_dir=tmp_path, delay=0, retry_backoff=(0, 0, 0),
                transport=httpx.MockTransport(handler)) as c:
        assert c.get_json("x") == {"ok": True}
    assert len(calls) == 3


def test_get_json_gives_up_and_does_not_retry_client_errors(tmp_path):
    calls = []

    def handler(request):
        calls.append(request.url.path)
        return httpx.Response(503 if request.url.path.endswith("a") else 404)

    with Client(cache_dir=tmp_path, delay=0, retry_backoff=(0, 0),
                transport=httpx.MockTransport(handler)) as c:
        with pytest.raises(httpx.HTTPStatusError):
            c.get_json("a")
        with pytest.raises(httpx.HTTPStatusError):
            c.get_json("b")
    assert len(calls) == 3 + 1
