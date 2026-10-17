"""Polite HTTP client shared by all portal adapters.

Adds randomised delays between requests, retries with exponential backoff on transient
errors, and turns anti-bot responses into :class:`PortalBlockedError`.
"""

from __future__ import annotations

import random
import time
from collections.abc import Mapping
from typing import Any

import httpx
import structlog

from mietcheck.collector.errors import PortalBlockedError
from mietcheck.probing import looks_blocked

log = structlog.get_logger(__name__)

RETRY_STATUS_CODES = frozenset({429, 500, 502, 503, 504})
MAX_ATTEMPTS = 4
BACKOFF_BASE_S = 5.0


class PoliteClient:
    """Thin wrapper around :class:`httpx.Client` with throttling and retries.

    ``stateless=True`` drops cookies before every request (like plain ``curl``). Kleinanzeigen
    assigns a 10x larger page variant via cookie; stateless requests get the compact one.
    """

    def __init__(
        self,
        user_agent: str,
        timeout_s: float,
        min_delay_s: float,
        max_delay_s: float,
        client: httpx.Client | None = None,
        stateless: bool = False,
    ) -> None:
        self._stateless = stateless
        self._min_delay_s = min_delay_s
        self._max_delay_s = max_delay_s
        self._last_request = 0.0
        self._client = client or httpx.Client(
            headers={"User-Agent": user_agent, "Accept-Language": "de-DE,de;q=0.9"},
            timeout=timeout_s,
            follow_redirects=True,
        )

    def close(self) -> None:
        """Close the underlying connection pool."""
        self._client.close()

    def request(
        self,
        method: str,
        url: str,
        *,
        headers: Mapping[str, str] | None = None,
        params: Mapping[str, Any] | None = None,
        json: Any = None,
        data: Mapping[str, Any] | None = None,
    ) -> httpx.Response:
        """Send a throttled request, retrying transient failures.

        Raises:
            PortalBlockedError: when the response looks like a bot block.
            httpx.HTTPError: when all retries fail.
        """
        for attempt in range(1, MAX_ATTEMPTS + 1):
            self._throttle()
            if self._stateless:
                self._client.cookies.clear()
            try:
                response = self._client.request(
                    method, url, headers=headers, params=params, json=json, data=data
                )
            except httpx.TransportError as exc:
                if attempt == MAX_ATTEMPTS:
                    raise
                self._backoff(attempt, url, str(exc))
                continue
            if response.status_code in RETRY_STATUS_CODES and attempt < MAX_ATTEMPTS:
                self._backoff(attempt, url, f"HTTP {response.status_code}")
                continue
            if looks_blocked(response.status_code, response.text):
                raise PortalBlockedError(f"{response.status_code} from {url}")
            response.raise_for_status()
            return response
        raise AssertionError("unreachable")  # pragma: no cover

    def get(self, url: str, **kwargs: Any) -> httpx.Response:
        """Throttled GET."""
        return self.request("GET", url, **kwargs)

    def post(self, url: str, **kwargs: Any) -> httpx.Response:
        """Throttled POST."""
        return self.request("POST", url, **kwargs)

    def _throttle(self) -> None:
        wait = random.uniform(self._min_delay_s, self._max_delay_s)
        elapsed = time.monotonic() - self._last_request
        if elapsed < wait:
            time.sleep(wait - elapsed)
        self._last_request = time.monotonic()

    @staticmethod
    def _backoff(attempt: int, url: str, reason: str) -> None:
        delay = BACKOFF_BASE_S * 2 ** (attempt - 1)
        log.warning("http.retry", url=url, attempt=attempt, reason=reason, delay_s=delay)
        time.sleep(delay)
