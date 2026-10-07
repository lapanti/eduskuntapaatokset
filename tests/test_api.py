import httpx
import pytest

from eduskuntapaatokset.api import Client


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
