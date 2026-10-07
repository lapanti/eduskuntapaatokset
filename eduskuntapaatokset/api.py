"""Client for the eduskunta open data API (avoindata.eduskunta.fi/api/v1).

Row-oriented tables: ``tables/<Table>/rows`` returns ``{columnNames, rowData, hasMore, pkName,
...}``. Pages are addressed with ``page``/``perPage`` or resumed by primary key with
``pkStartValue`` — but not every table honours it: ``MemberOfParliament`` ignores it and always
restarts at the lowest id (observed 2026-10-06), so ``rows`` pages by offset. Responses are cached
on disk; requests are rate-limited.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Iterator
from pathlib import Path
from urllib.parse import urlencode

import httpx

log = logging.getLogger(__name__)

BASE_URL = "https://avoindata.eduskunta.fi/api/v1"
USER_AGENT = "eduskuntapaatokset/0.1 (lauri@laurilavanti.fi)"
REQUEST_DELAY = 0.5  # seconds between requests
PAGE_SIZE = 100
RETRY_BACKOFF = (5.0, 30.0, 120.0)  # seconds before each retry of a transient failure


def _transient(exc: Exception) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    return (isinstance(exc, httpx.HTTPStatusError)
            and (exc.response.status_code >= 500 or exc.response.status_code == 429))


class Client:
    def __init__(
        self,
        *,
        base_url: str = BASE_URL,
        cache_dir: Path = Path("data/cache"),
        delay: float = REQUEST_DELAY,
        retry_backoff: tuple[float, ...] = RETRY_BACKOFF,
        transport: httpx.BaseTransport | None = None,
    ):
        self.base_url = base_url.rstrip("/")
        self.cache_dir = cache_dir
        self.delay = delay
        self.retry_backoff = retry_backoff
        self._last = 0.0
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=60.0,
            transport=transport,
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._client.close()

    def _cache_path(self, path: str, params: dict) -> Path:
        key = hashlib.sha1(f"{path}?{urlencode(sorted(params.items()))}".encode()).hexdigest()[:20]
        return self.cache_dir / path.strip("/").replace("/", "_") / f"{key}.json"

    def get_json(self, path: str, params: dict | None = None, *, refresh: bool = False) -> dict | list:
        params = params or {}
        cache = self._cache_path(path, params)
        if cache.exists() and not refresh:
            return json.loads(cache.read_text())
        url = f"{self.base_url}/{path.lstrip('/')}"
        for attempt in range(len(self.retry_backoff) + 1):
            try:
                data = self._get(url, params)
                break
            except httpx.HTTPError as exc:
                if not _transient(exc) or attempt == len(self.retry_backoff):
                    raise
                wait = self.retry_backoff[attempt]
                log.warning("GET %s %s failed (%s); retry in %.0fs", url, params, exc, wait)
                time.sleep(wait)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(data, ensure_ascii=False))
        return data

    def _get(self, url: str, params: dict) -> dict | list:
        elapsed = time.monotonic() - self._last
        if elapsed < self.delay:
            time.sleep(self.delay - elapsed)
        self._last = time.monotonic()
        log.info("GET %s %s", url, params)
        resp = self._client.get(url, params=params)
        resp.raise_for_status()
        return resp.json()

    def tables(self) -> list[str]:
        return self.get_json("tables/")

    def counts(self) -> dict[str, int]:
        return {r["tableName"]: r["rowCount"] for r in self.get_json("tables/counts")}

    def rows(
        self,
        table: str,
        *,
        column: str | None = None,
        value: str | None = None,
        per_page: int = PAGE_SIZE,
        refresh: bool = False,
    ) -> Iterator[dict]:
        """Yield every row of *table* as a dict, optionally filtered on one column.

        Pages with ``page``/``perPage`` until ``hasMore`` is false. String cells are stripped:
        the API pads fixed-width columns with spaces.
        """
        page = 0
        while True:
            params: dict = {"perPage": per_page, "page": page}
            if column is not None:
                params["columnName"] = column
                params["columnValue"] = value
            data = self.get_json(f"tables/{table}/rows", params, refresh=refresh)
            cols = data.get("columnNames") or []
            for raw in data.get("rowData") or []:
                yield {c: (v.strip() if isinstance(v, str) else v) for c, v in zip(cols, raw)}
            if not data.get("hasMore"):
                return
            page += 1
