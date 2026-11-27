"""Client for the eduskunta's new open data API, ``api.eduskunta.fi`` (OpenAPI at ``/openapi.json``).

The old row tables (``avoindata.eduskunta.fi``, ``api.py``) are being emptied: on 2026-11-26
``SaliDBAanestys`` had 166 rows left. Votes, speeches and parliamentary matters now come from here.

Two ways in, both used:

- ``GET /api/v1/...`` for single objects, e.g. ``taysistunnot/aanestykset/2026-94-5``.
- ``POST /api/v1/search/dataset``: a bulk search job. The response is a ``jobId``; the job's status
  (``GET search/dataset/status/<jobId>``) eventually carries a signed S3 ``resultUrl`` with the
  results as NDJSON, one search result per line. Unlike ``POST /search`` it has no 10 000-result
  ceiling and no paging.

Every dataset is checked against ``POST /search/count`` for the same expression, and duplicate ids
are counted, so a short or padded result is reported rather than trusted (the old API's paging
was not trustworthy either). Filters use ``stringValue`` (exact, keyword fields): ``match`` is a
fuzzy text match and over-counts (written questions: 53 841 by ``match``, 41 906 by
``stringValue``, 2026-11-26).

Limits stated by the API: 180 GET and 90 POST requests per minute per IP. This client keeps to at
most 2 requests/s overall and spaces POSTs ≥ 0.7 s apart. Results are cached on disk, datasets as
gzipped NDJSON keyed by the request body; the signed ``resultUrl`` is never logged or cached.
"""

from __future__ import annotations

import gzip
import hashlib
import json
import logging
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import quote

import httpx

from eduskuntapaatokset.api import RETRY_BACKOFF, USER_AGENT

log = logging.getLogger(__name__)

BASE_URL = "https://api.eduskunta.fi/api/v1"
GET_DELAY = 0.5
POST_DELAY = 0.7  # 90 POST/min
POLL_INTERVAL = 3.0
POLL_TIMEOUT = 1800.0


class DatasetError(RuntimeError):
    pass


def _transient(exc: Exception) -> bool:
    if isinstance(exc, httpx.TransportError):
        return True
    return (isinstance(exc, httpx.HTTPStatusError)
            and (exc.response.status_code >= 500 or exc.response.status_code == 429))


def current_year() -> int:
    return time.gmtime().tm_year


def stale(year: int | None, refresh: bool) -> bool:
    """Whether a per-year dataset must be refetched: on ``refresh``, and always for the current
    year (or later), which is still growing; past years are read from the cache."""
    return refresh or (year is not None and year >= current_year())


def exact(prop: str, value: str) -> dict:
    """Exact-match expression on a keyword property."""
    return {"property": prop, "stringValue": value}


def all_of(*exprs: dict | None) -> dict | None:
    exprs = [e for e in exprs if e]
    if not exprs:
        return None
    return exprs[0] if len(exprs) == 1 else {"and": exprs}


@dataclass
class Dataset:
    """One dataset search: its rows by id and the checks made on it."""

    category: str
    expression: dict | None
    expected: int  # POST /search/count for the same expression
    rows: dict[str, dict] = field(default_factory=dict)
    lines: int = 0  # NDJSON lines read
    duplicates: int = 0  # ids seen more than once
    from_cache: bool = False

    @property
    def complete(self) -> bool:
        return len(self.rows) == self.expected and self.duplicates == 0


class EduskuntaApi:
    def __init__(self, *, base_url: str = BASE_URL, cache_dir: Path = Path("data/cache"),
                 get_delay: float = GET_DELAY, post_delay: float = POST_DELAY,
                 poll_interval: float = POLL_INTERVAL,
                 retry_backoff: tuple[float, ...] = RETRY_BACKOFF,
                 transport: httpx.BaseTransport | None = None):
        self.base_url = base_url.rstrip("/")
        self.cache_dir = Path(cache_dir) / "api.eduskunta.fi"
        self.get_delay = get_delay
        self.post_delay = post_delay
        self.poll_interval = poll_interval
        self.retry_backoff = retry_backoff
        self._last = 0.0
        self._last_post = 0.0
        self._client = httpx.Client(
            headers={"User-Agent": USER_AGENT, "Accept": "application/json"},
            timeout=300.0, transport=transport, follow_redirects=True,
        )

    def __enter__(self):
        return self

    def __exit__(self, *exc):
        self._client.close()

    # -- transport ------------------------------------------------------------------------------

    def _wait(self, post: bool) -> None:
        now = time.monotonic()
        wait = self.get_delay - (now - self._last)
        if post:
            wait = max(wait, self.post_delay - (now - self._last_post))
        if wait > 0:
            time.sleep(wait)
        self._last = time.monotonic()
        if post:
            self._last_post = self._last

    def _request(self, method: str, url: str, *, body: dict | None = None,
                 log_url: str | None = None) -> httpx.Response:
        for attempt in range(len(self.retry_backoff) + 1):
            self._wait(method == "POST")
            log.info("%s %s", method, log_url or url)
            try:
                resp = self._client.request(method, url, json=body)
                resp.raise_for_status()
                return resp
            except httpx.HTTPError as exc:
                if not _transient(exc) or attempt == len(self.retry_backoff):
                    raise
                wait = self.retry_backoff[attempt]
                log.warning("%s %s failed (%s); retry in %.0fs", method, log_url or url,
                            type(exc).__name__, wait)
                time.sleep(wait)
        raise AssertionError("unreachable")

    # -- single objects -------------------------------------------------------------------------

    def url(self, path: str) -> str:
        return f"{self.base_url}/{quote(path.lstrip('/'), safe='/-')}"

    def get_json(self, path: str, *, refresh: bool = False) -> dict | list | None:
        """GET one object, cached. A 404 is cached and returned as None."""
        key = hashlib.sha1(path.encode()).hexdigest()[:20]
        cache = self.cache_dir / "get" / f"{key}.json"
        if cache.exists() and not refresh:
            return json.loads(cache.read_text())["data"]
        try:
            data = self._request("GET", self.url(path)).json()
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 404:
                raise
            data = None
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps({"path": path, "data": data}, ensure_ascii=False))
        return data

    def get_text(self, path: str, *, refresh: bool = False) -> str | None:
        """GET one non-JSON object (e.g. a document's raw XML), cached. A 404 returns None."""
        key = hashlib.sha1(path.encode()).hexdigest()[:20]
        cache = self.cache_dir / "get" / f"{key}.txt.gz"
        missing = cache.with_suffix("").with_suffix(".404")
        if not refresh:
            if cache.exists():
                return gzip.decompress(cache.read_bytes()).decode()
            if missing.exists():
                return None
        try:
            text = self._request("GET", self.url(path)).text
        except httpx.HTTPStatusError as exc:
            if exc.response.status_code != 404:
                raise
            cache.unlink(missing_ok=True)  # a refresh that finds nothing must not leave the old
            missing.parent.mkdir(parents=True, exist_ok=True)
            missing.write_text(path)
            return None
        missing.unlink(missing_ok=True)
        cache.parent.mkdir(parents=True, exist_ok=True)
        cache.write_bytes(gzip.compress(text.encode()))
        return text

    def document_xml(self, edktunnus: str, *, refresh: bool = False) -> str | None:
        """The raw XML of one document (``asiakirjat/edktunnus/{id}/xml``; redirects to S3)."""
        return self.get_text(f"asiakirjat/edktunnus/{edktunnus}/xml", refresh=refresh)

    def vote(self, vote_key: str, *, refresh: bool = False) -> dict | None:
        """One roll call by ``"<year>-<session>-<number>"``; None if the API has no such vote."""
        data = self.get_json(f"taysistunnot/aanestykset/{vote_key}", refresh=refresh)
        return data if data and data.get("id") else None

    # -- search ---------------------------------------------------------------------------------

    def count(self, category: str, expression: dict | None = None) -> int:
        body: dict = {"category": category, "combinedSearch": False}
        if expression:
            body["expression"] = expression
        return int(self._request("POST", f"{self.base_url}/search/count", body=body)
                   .json()["count"])

    def dataset(self, category: str, expression: dict | None, *, sort: list[dict],
                fields: dict | None = None, refresh: bool = False) -> Dataset:
        """Every search result of *category* matching *expression*, by id, with its checks.

        Cached as gzipped NDJSON keyed by the request body; ``refresh`` refetches.
        """
        body: dict = {"category": category, "combinedSearch": False, "sort": sort}
        if expression:
            body["expression"] = expression
        if fields:
            body["fields"] = fields
        canon = json.dumps(body, sort_keys=True, ensure_ascii=False)
        key = hashlib.sha1(canon.encode()).hexdigest()[:20]
        cache = self.cache_dir / "dataset" / category / f"{key}.ndjson.gz"
        meta_path = cache.with_suffix("").with_suffix(".json")
        if cache.exists() and meta_path.exists() and not refresh:
            meta = json.loads(meta_path.read_text())
            ds = Dataset(category, expression, meta["expected"], from_cache=True)
            raw = gzip.decompress(cache.read_bytes())
        else:
            expected = self.count(category, expression)
            raw = self._run_job(body)
            cache.parent.mkdir(parents=True, exist_ok=True)
            cache.write_bytes(gzip.compress(raw))
            meta_path.write_text(json.dumps({"body": body, "expected": expected,
                                             "fetched_at": time.strftime("%Y-%m-%dT%H:%M:%SZ",
                                                                         time.gmtime())},
                                            ensure_ascii=False))
            ds = Dataset(category, expression, expected)
        for line in raw.splitlines():
            if not line.strip():
                continue
            ds.lines += 1
            r = json.loads(line)
            if r["id"] in ds.rows:
                ds.duplicates += 1
            ds.rows[r["id"]] = r
        log.info("dataset %s %s: %d rows, %d expected, %d duplicates%s", category,
                 json.dumps(expression, ensure_ascii=False), len(ds.rows), ds.expected,
                 ds.duplicates, " (cache)" * ds.from_cache)
        return ds

    def _run_job(self, body: dict) -> bytes:
        job = self._request("POST", f"{self.base_url}/search/dataset", body=body).json()["jobId"]
        started = time.monotonic()
        while True:
            time.sleep(self.poll_interval)
            status = self._request("GET", f"{self.base_url}/search/dataset/status/{job}").json()
            if status["status"] == "COMPLETED":
                break
            if status["status"] == "FAILED":
                raise DatasetError(f"dataset job {job} failed: {body}")
            if time.monotonic() - started > POLL_TIMEOUT:
                raise DatasetError(f"dataset job {job} still {status['status']} after "
                                   f"{POLL_TIMEOUT:.0f}s")
        if not status.get("resultUrl"):
            return b""  # an empty result has no file
        # signed URL: never logged
        return self._request("GET", status["resultUrl"],
                             log_url=f"<dataset result {job}>").content
