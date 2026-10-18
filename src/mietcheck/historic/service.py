"""Use cases: enumerate archived captures and turn them into historic observations."""

from __future__ import annotations

import httpx
import structlog

from mietcheck.collector.errors import PortalBlockedError
from mietcheck.historic.parsers import parse_capture
from mietcheck.historic.repository import HistoricRepository
from mietcheck.historic.wayback import WaybackClient

log = structlog.get_logger(__name__)
ENQUEUE_BATCH = 500
# An archived portal page always mentions the portal's domain.
PORTAL_MARKERS = {"immoscout": "immobilienscout24"}
# The archive's own error pages are transient: retry later instead of marking the capture.
ARCHIVE_ERROR_MARKERS = ("temporarily offline", "internet archive: ", "too many requests")
MIN_CAPTURE_BYTES = 2000  # redirect stubs and empty records cannot hold a result list


class HistoricService:
    """Wayback-based historic collection for one source (portal)."""

    def __init__(self, source: str, wayback: WaybackClient, repo: HistoricRepository) -> None:
        self._source = source
        self._wayback = wayback
        self._repo = repo

    def enumerate(self, url_prefix: str, must_contain: str) -> int:
        """Queue distinct captures under ``url_prefix`` whose URL contains ``must_contain``.

        Returns the number of newly queued captures.
        """
        new = 0
        batch = []
        for capture in self._wayback.captures(url_prefix):
            if must_contain.lower() not in capture.original.lower():
                continue
            batch.append(capture)
            if len(batch) >= ENQUEUE_BATCH:
                new += self._repo.enqueue(self._source, batch)
                batch = []
        new += self._repo.enqueue(self._source, batch)
        log.info("historic.enumerated", source=self._source, prefix=url_prefix, new=new)
        return new

    def process(self, limit: int) -> int:
        """Download and parse up to ``limit`` pending captures; return listings extracted."""
        extracted = 0
        for capture in self._repo.pending(self._source, limit):
            if capture.length is not None and capture.length < MIN_CAPTURE_BYTES:
                self._repo.save_result(self._source, capture, [], "empty")
                continue
            try:
                html = self._wayback.fetch(capture)
            except PortalBlockedError:
                log.warning("historic.rate_limited", source=self._source)
                break
            except httpx.HTTPError as exc:
                log.warning("historic.fetch_failed", url=capture.original, error=str(exc))
                self._repo.save_result(self._source, capture, [], "failed")
                continue
            if _is_archive_error(html):
                log.warning("historic.archive_error_page", url=capture.original)
                break
            if not self._looks_like_portal_page(html):
                # Empty body or unrelated content: permanent, never retry (one such capture
                # blocked the whole queue for 17 h on 2026-10-17/18).
                self._repo.save_result(self._source, capture, [], "empty")
                continue
            listings = parse_capture(self._source, html)
            self._repo.save_result(
                self._source, capture, listings, "parsed" if listings else "empty"
            )
            extracted += len(listings)
        log.info("historic.processed", source=self._source, listings=extracted)
        return extracted

    def _looks_like_portal_page(self, html: str) -> bool:
        marker = PORTAL_MARKERS.get(self._source, self._source)
        return marker in html[:200_000].lower()


def _is_archive_error(html: str) -> bool:
    head = html[:5000].lower()
    return any(marker in head for marker in ARCHIVE_ERROR_MARKERS)
