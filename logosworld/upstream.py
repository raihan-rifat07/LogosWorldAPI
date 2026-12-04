"""Polite upstream client for logos-world.net.

- max 1 request/second (threading lock + monotonic clock)
- timeout 15 s, up to 2 retries (3 attempts) on transport errors / 5xx
- honours robots.txt Disallow list for the paths we must never fetch
- raises UpstreamNotFound (404) / UpstreamUnavailable (403/timeout/5xx)
"""

from __future__ import annotations

import os
import threading
import time

import httpx

BASE = "https://logos-world.net"
UA = ("LogosWorldAPI/1.0 (+https://logos-world.net; reference use only) "
      "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/120.0 Safari/537.36")

# robots.txt Disallow paths (verified 2026-12-04) — never fetch these.
DISALLOWED_PREFIXES = ("/wp-admin/", "/?p=", "/?az")
DISALLOWED_EXACT = ("/sitemap.xml", "/sitemap_index.xml")


class UpstreamNotFound(Exception):
    pass


class UpstreamUnavailable(Exception):
    def __init__(self, message: str, retry_after: int = 60):
        super().__init__(message)
        self.retry_after = retry_after


class UpstreamClient:
    def __init__(self, min_interval: float = 1.0, timeout: float = 15.0,
                 min_file_interval: float = 0.25):
        self._lock = threading.Lock()
        self._last = 0.0
        self.min_interval = min_interval
        # Static file downloads (wp-content images) get their own, looser
        # budget: they are cacheable bytes, not scraped pages, and the
        # /media proxy fires dozens of them per gallery view. 4/s is still
        # gentle, but it stops a gallery load from starving the API for
        # a minute behind the 1 req/s HTML throttle.
        self._file_lock = threading.Lock()
        self._file_last = 0.0
        self.min_file_interval = min_file_interval
        # Last upstream outcome, for the admin stats endpoint.
        self.last_ok_at: float | None = None
        self.last_error: str | None = None
        self.last_error_at: float | None = None
        # httpx 0.28 crashes on this VM's NO_PROXY (bracketed IPv6 entries
        # like "[::1]") while parsing env proxies, so pass the proxy
        # explicitly and disable env parsing. Upstream is always external,
        # so no_proxy handling is not needed here.
        proxy = (os.environ.get("https_proxy") or os.environ.get("HTTPS_PROXY")
                 or os.environ.get("http_proxy") or os.environ.get("HTTP_PROXY")
                 or os.environ.get("all_proxy") or os.environ.get("ALL_PROXY"))
        self._client = httpx.Client(
            base_url=BASE, headers={"User-Agent": UA}, timeout=timeout,
            follow_redirects=True, proxy=proxy or None, trust_env=False)

    def _record_ok(self) -> None:
        self.last_ok_at = time.time()
        self.last_error = None

    def _record_err(self, message: str) -> None:
        self.last_error = str(message)
        self.last_error_at = time.time()

    def _check_allowed(self, path: str) -> None:
        if path in DISALLOWED_EXACT or any(
                path.startswith(p) for p in DISALLOWED_PREFIXES):
            raise ValueError(f"refusing disallowed upstream path: {path}")

    def _throttle(self) -> None:
        # Sleep outside the lock so queued threads don't pile up on it;
        # only the timestamp update is locked.
        with self._lock:
            wait = self.min_interval - (time.monotonic() - self._last)
        if wait > 0:
            time.sleep(wait)
        with self._lock:
            self._last = time.monotonic()

    def _throttle_file(self) -> None:
        with self._file_lock:
            wait = self.min_file_interval - (time.monotonic() - self._file_last)
        if wait > 0:
            time.sleep(wait)
        with self._file_lock:
            self._file_last = time.monotonic()

    def get(self, path: str) -> str:
        self._check_allowed(path)
        last_exc: Exception | None = None
        for _ in range(3):
            self._throttle()
            try:
                r = self._client.get(path)
            except httpx.HTTPError as exc:
                last_exc = exc
                continue
            if r.status_code == 404:
                raise UpstreamNotFound(path)
            if r.status_code == 403:
                self._record_err("upstream 403 (likely Cloudflare)")
                raise UpstreamUnavailable(
                    "upstream blocked the request (403, likely Cloudflare)")
            if r.status_code >= 500:
                last_exc = RuntimeError(f"upstream {r.status_code}")
                continue
            r.raise_for_status()
            self._record_ok()
            return r.text
        self._record_err(f"upstream fetch failed: {last_exc}")
        raise UpstreamUnavailable(f"upstream fetch failed: {last_exc}")

    def post_form(self, path: str, data: dict) -> str:
        self._check_allowed(path)
        last_exc: Exception | None = None
        for _ in range(3):
            self._throttle()
            try:
                r = self._client.post(path, data=data)
            except httpx.HTTPError as exc:
                last_exc = exc
                continue
            if r.status_code == 404:
                raise UpstreamNotFound(path)
            if r.status_code == 403:
                self._record_err("upstream 403 (likely Cloudflare)")
                raise UpstreamUnavailable(
                    "upstream blocked the request (403, likely Cloudflare)")
            if r.status_code >= 500:
                last_exc = RuntimeError(f"upstream {r.status_code}")
                continue
            r.raise_for_status()
            self._record_ok()
            return r.text
        self._record_err(f"upstream POST failed: {last_exc}")
        raise UpstreamUnavailable(f"upstream POST failed: {last_exc}")

    def get_bytes(self, url: str) -> tuple[bytes, str]:
        """Direct file GET (absolute upstream URL). Static files use the
        looser file budget (see __init__); same retries as HTML fetches."""
        last_exc: Exception | None = None
        for _ in range(3):
            self._throttle_file()
            try:
                r = self._client.get(url)
            except httpx.HTTPError as exc:
                last_exc = exc
                continue
            if r.status_code == 404:
                raise UpstreamNotFound(url)
            if r.status_code == 403:
                self._record_err("upstream 403 (likely Cloudflare)")
                raise UpstreamUnavailable(
                    "upstream blocked the request (403, likely Cloudflare)")
            if r.status_code >= 500:
                last_exc = RuntimeError(f"upstream {r.status_code}")
                continue
            r.raise_for_status()
            ctype = r.headers.get("content-type", "application/octet-stream")
            self._record_ok()
            return r.content, ctype.split(";")[0].strip()
        self._record_err(f"upstream file fetch failed: {last_exc}")
        raise UpstreamUnavailable(f"upstream file fetch failed: {last_exc}")

    def close(self) -> None:
        self._client.close()
