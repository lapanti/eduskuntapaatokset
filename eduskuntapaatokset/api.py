"""Client for the eduskunta open data API (avoindata.eduskunta.fi/api/v1).

Row-oriented tables: ``tables/<Table>/rows`` returns ``{columnNames, rowData, hasMore, pkName,
...}``. Pages are addressed with ``page``/``perPage`` or resumed by primary key with
``pkStartValue`` — but not every table honours it: ``MemberOfParliament`` ignores it and always
restarts at the lowest id (observed 2026-10-06), so ``rows`` pages by offset. Responses are cached
on disk; requests are rate-limited.

Offset paging is unreliable: once a result spans more than one page, each request returns a random
selection, so the pages of one pass repeat some rows and miss others (``sortColumn`` is ignored
too). ``complete_rows`` therefore draws the whole result repeatedly and merges the draws by primary
key. CloudFront caches each URL, so draw n uses ``perPage = 101 − n``, a URL of its own.
"""

from __future__ import annotations

import hashlib
import json
import logging
import time
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode

import httpx

log = logging.getLogger(__name__)

BASE_URL = "https://avoindata.eduskunta.fi/api/v1"
USER_AGENT = "eduskuntapaatokset/0.1 (lauri@laurilavanti.fi)"
REQUEST_DELAY = 0.5  # seconds between requests
PAGE_SIZE = 100
RETRY_BACKOFF = (5.0, 30.0, 120.0)  # seconds before each retry of a transient failure
# a single draw often adds nothing new even when rows are still missing, so a result counts as
# complete only after two fruitless draws in a row; the draw cap is a safety ceiling, and hitting
# it means the result did not converge
MAX_IDLE_DRAWS = 2
MAX_DRAWS = 30


def _transient(exc: Exception) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    return (isinstance(exc, httpx.HTTPStatusError)
            and (exc.response.status_code >= 500 or exc.response.status_code == 429))


@dataclass
class Draws:
    """Rows of one table, or one filter of it, merged by primary key over repeated draws.

    A row whose filter column is not *value* is the API's error, not data: it is counted in
    ``foreign`` and not kept. A key seen again with different content is counted in ``conflicts``
    and the later version is kept: draw 1 may come from the local cache, later draws are fresh.
    """

    key: str
    column: str | None = None
    value: str | None = None
    rows: dict[str, dict] = field(default_factory=dict)
    foreign: set[str] = field(default_factory=set)
    conflicts: set[str] = field(default_factory=set)
    new_per_draw: list[int] = field(default_factory=list)
    pages: int = 0  # pages of the first draw
    replayed: int = 0  # draws served at least partly from CloudFront's cache
    stop: str | None = None  # target | single_page | idle | max_draws

    @property
    def draws(self) -> int:
        return len(self.new_per_draw)

    @property
    def converged(self) -> bool:
        return self.stop in ("target", "single_page", "idle")

    def add(self, rows: Iterable[dict]) -> int:
        """Merge one draw; return how many keys were new."""
        new = 0
        for r in rows:
            k = r[self.key]
            if self.column is not None and r.get(self.column) != self.value:
                self.foreign.add(k)
            elif (old := self.rows.get(k)) is None:
                self.rows[k] = r
                new += 1
            elif old != r:
                self.conflicts.add(k)
                self.rows[k] = r
        self.new_per_draw.append(new)
        return new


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
        self.cdn_hits = 0  # responses CloudFront served from its cache (x-cache: Hit …)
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
        self.cdn_hits += resp.headers.get("x-cache", "").startswith("Hit")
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

        One pass, paged with ``page``/``perPage`` until ``hasMore`` is false; over more than one
        page it can repeat and miss rows (see ``complete_rows``). String cells are stripped: the
        API pads fixed-width columns with spaces.
        """
        for data in self._pages(table, column, value, per_page, refresh):
            yield from _cells(data)

    def _pages(self, table: str, column: str | None, value: str | None, per_page: int,
               refresh: bool) -> Iterator[dict]:
        page = 0
        while True:
            params: dict = {"perPage": per_page, "page": page}
            if column is not None:
                params["columnName"] = column
                params["columnValue"] = value
            data = self.get_json(f"tables/{table}/rows", params, refresh=refresh)
            yield data
            if not data.get("hasMore"):
                return
            page += 1

    def draw(self, table: str, n: int, *, key: str | None = None, column: str | None = None,
             value: str | None = None, refresh: bool = False) -> tuple[list[dict], int, bool]:
        """Draw *n* (1-based) of every row: ``(rows, pages, replayed)``.

        Draw n pages with ``perPage = PAGE_SIZE + 1 − n``, a URL no other draw uses, and bypasses
        the local cache from draw 2 on. ``replayed`` is true when CloudFront served any page from
        its cache, i.e. the draw may repeat an earlier one rather than being fresh. *key*, if given,
        must be the table's ``pkName``.
        """
        hits, rows, pages = self.cdn_hits, [], 0
        for data in self._pages(table, column, value, PAGE_SIZE + 1 - n, refresh or n > 1):
            pages += 1
            if key is not None and data.get("pkName") not in (None, key):
                raise ValueError(f"{table}: primary key is {data['pkName']!r}, not {key!r}")
            rows.extend(_cells(data))
        return rows, pages, self.cdn_hits > hits

    def complete_rows(self, table: str, *, key: str, column: str | None = None,
                      value: str | None = None, target: int | None = None,
                      max_draws: int = MAX_DRAWS, max_idle: int = MAX_IDLE_DRAWS,
                      refresh: bool = False) -> Draws:
        """Every row of *table* (filtered on *column* = *value*), merged by *key* over draws.

        Stops when ``target`` rows are reached, when the first draw is a single page (the API
        returns a one-page result whole), when ``max_idle`` draws in a row add nothing, or at
        ``max_draws``; ``Draws.stop`` says which, and only the last means not converged. A draw
        CloudFront replayed from its cache is not counted as idle: it is not a fresh selection.
        """
        d = Draws(key, column, value)
        idle = 0
        while d.draws < max_draws:
            rows, pages, replayed = self.draw(table, d.draws + 1, key=key, column=column,
                                              value=value, refresh=refresh)
            new = d.add(rows)
            d.replayed += replayed
            if d.draws == 1:
                d.pages = pages
                if pages == 1:
                    d.stop = "single_page"
                    return d
            log.debug("%s %s=%s draw %d: %d rows, %d new, %d merged%s", table, column, value,
                      d.draws, len(rows), new, len(d.rows), " (CloudFront replay)" * replayed)
            if target is not None and len(d.rows) >= target:
                d.stop = "target"
                return d
            if new:
                idle = 0
            elif not replayed:
                idle += 1
            if idle >= max_idle:
                d.stop = "idle"
                return d
        d.stop = "max_draws"
        return d


def _cells(data: dict) -> Iterator[dict]:
    cols = data.get("columnNames") or []
    for raw in data.get("rowData") or []:
        yield {c: (v.strip() if isinstance(v, str) else v) for c, v in zip(cols, raw)}
