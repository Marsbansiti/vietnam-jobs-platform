"""Resilient HTTP client with robots.txt compliance, per-domain rate limiting, and retry handling."""

from __future__ import annotations

import logging
import threading
import time
from typing import Any, Dict, Optional
from urllib.parse import urlparse
from urllib.robotparser import RobotFileParser

import httpx
from tenacity import retry, retry_if_exception_type, stop_after_attempt, wait_exponential

logger = logging.getLogger(__name__)


class RateLimitedHttpClient:
    """Thread-safe HTTP client honoring robots.txt, rate limits, and retries."""

    def __init__(
        self,
        user_agent: str,
        timeout: float = 15.0,
        min_delay_seconds: float = 0.35,
        respect_robots_txt: bool = True,
    ) -> None:
        self.user_agent = user_agent
        self.timeout = timeout
        self.min_delay_seconds = min_delay_seconds
        self.respect_robots_txt = respect_robots_txt
        self._domain_locks: Dict[str, threading.Lock] = {}
        self._last_request_ts: Dict[str, float] = {}
        self._robots_cache: Dict[str, Optional[RobotFileParser]] = {}
        self._global_lock = threading.Lock()
        self._client = httpx.Client(
            timeout=timeout,
            follow_redirects=True,
            headers={
                "User-Agent": user_agent,
                "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
            },
        )

    def close(self) -> None:
        self._client.close()

    def __enter__(self) -> "RateLimitedHttpClient":
        return self

    def __exit__(self, *_args: Any) -> None:
        self.close()

    def _throttle(self, domain: str) -> None:
        with self._global_lock:
            lock = self._domain_locks.setdefault(domain, threading.Lock())
        with lock:
            last = self._last_request_ts.get(domain, 0.0)
            elapsed = time.monotonic() - last
            if elapsed < self.min_delay_seconds:
                time.sleep(self.min_delay_seconds - elapsed)
            self._last_request_ts[domain] = time.monotonic()

    def is_allowed_by_robots(self, url: str) -> bool:
        if not self.respect_robots_txt:
            return True
        parsed = urlparse(url)
        base = f"{parsed.scheme}://{parsed.netloc}"
        if base not in self._robots_cache:
            rp = RobotFileParser()
            robots_url = f"{base}/robots.txt"
            try:
                resp = self._client.get(robots_url, timeout=min(self.timeout, 6.0))
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                    self._robots_cache[base] = rp
                else:
                    self._robots_cache[base] = None
            except Exception:
                self._robots_cache[base] = None
        cached = self._robots_cache.get(base)
        if cached is None:
            return True
        return cached.can_fetch(self.user_agent, url)

    @retry(
        stop=stop_after_attempt(2),
        wait=wait_exponential(multiplier=0.5, min=0.5, max=2.5),
        retry=retry_if_exception_type((httpx.TimeoutException, httpx.TransportError)),
        reraise=True,
    )
    def request(
        self,
        method: str,
        url: str,
        *,
        json: Optional[Dict[str, Any]] = None,
        params: Optional[Dict[str, Any]] = None,
        headers: Optional[Dict[str, str]] = None,
        check_robots: bool = True,
    ) -> Optional[httpx.Response]:
        parsed = urlparse(url)
        if check_robots and not self.is_allowed_by_robots(url):
            logger.info("Skipping URL disallowed by robots.txt: %s", url)
            return None

        self._throttle(parsed.netloc)
        resp = self._client.request(method, url, json=json, params=params, headers=headers)
        if resp.status_code == 429:
            retry_after = float(resp.headers.get("Retry-After", "2") or "2")
            time.sleep(min(retry_after, 10.0))
            resp = self._client.request(method, url, json=json, params=params, headers=headers)
        return resp

    def get(self, url: str, **kwargs: Any) -> Optional[httpx.Response]:
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> Optional[httpx.Response]:
        return self.request("POST", url, **kwargs)
