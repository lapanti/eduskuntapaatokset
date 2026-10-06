import httpx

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
