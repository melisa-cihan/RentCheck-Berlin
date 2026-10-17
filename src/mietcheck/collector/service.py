"""Collection use cases: crawl search pages and fetch detail pages."""

from __future__ import annotations

from dataclasses import dataclass

import httpx
import structlog

from mietcheck.collector.base import PortalAdapter
from mietcheck.collector.errors import CollectorError, ParseError, PortalBlockedError
from mietcheck.storage.sqlite_repo import ListingRepository

log = structlog.get_logger(__name__)
INCOMPLETE_ALERT_SHARE = 0.5


@dataclass(frozen=True)
class CrawlResult:
    """Counters of one search run."""

    pages: int
    seen: int
    new: int
    status: str
    message: str | None = None


class CollectionService:
    """Runs search and detail collection for one portal against one repository."""

    def __init__(self, adapter: PortalAdapter, repo: ListingRepository) -> None:
        self._adapter = adapter
        self._repo = repo

    @property
    def portal(self) -> str:
        """Name of the portal this service collects from."""
        return self._adapter.name

    def crawl(self, max_pages: int, *, stop_when_known: bool) -> CrawlResult:
        """Walk result pages (newest first).

        Args:
            max_pages: upper bound of pages to request.
            stop_when_known: incremental mode; stop at the first page without new listings.
        """
        kind = "search_incremental" if stop_when_known else "search_full"
        run_id = self._repo.start_run(self.portal, kind)
        pages = seen = new = 0
        status, message = "ok", None
        try:
            page_no = 1
            while page_no <= max_pages:
                page = self._adapter.search_page(page_no)
                if not page.stubs:
                    break
                pages += 1
                seen += len(page.stubs)
                page_new = self._repo.upsert_seen(page.stubs, self._adapter.has_details)
                new += page_new
                if stop_when_known and page_new == 0:
                    break
                if page.total_pages is not None and page_no >= page.total_pages:
                    break
                page_no += 1
        except PortalBlockedError as exc:
            status, message = "blocked", str(exc)
        except (ParseError, httpx.HTTPError, CollectorError) as exc:
            status, message = "failed", f"{type(exc).__name__}: {exc}"
        self._repo.finish_run(
            run_id, status=status, pages=pages, seen=seen, new=new, message=message
        )
        log.info(
            "crawl.done",
            portal=self.portal,
            kind=kind,
            pages=pages,
            seen=seen,
            new=new,
            status=status,
            message=message,
        )
        return CrawlResult(pages=pages, seen=seen, new=new, status=status, message=message)

    def fetch_details(self, limit: int) -> CrawlResult:
        """Fetch up to ``limit`` pending detail pages; stop immediately when blocked."""
        if not self._adapter.has_details:
            return CrawlResult(pages=0, seen=0, new=0, status="ok")
        run_id = self._repo.start_run(self.portal, "details")
        done = errors = incomplete = 0
        status, message = "ok", None
        for stub in self._repo.pending_details(self.portal, limit):
            try:
                detail = self._adapter.fetch_detail(stub)
            except PortalBlockedError as exc:
                status, message = "blocked", str(exc)
                break
            except (ParseError, httpx.HTTPError, ValueError) as exc:
                errors += 1
                self._repo.mark_detail_failed(self.portal, stub.listing_id)
                log.warning(
                    "detail.failed",
                    portal=self.portal,
                    listing_id=stub.listing_id,
                    error=f"{type(exc).__name__}: {exc}",
                )
                continue
            if detail is not None:
                self._repo.save_detail(detail)
                done += 1
                incomplete += not self._adapter.detail_is_complete(detail)
        if done and incomplete / done > INCOMPLETE_ALERT_SHARE:
            message = f"{incomplete}/{done} detail pages without structured fields (layout change?)"
            log.error("details.incomplete", portal=self.portal, incomplete=incomplete, done=done)
        self._repo.finish_run(
            run_id, status=status, seen=done + errors, new=done, errors=errors, message=message
        )
        log.info("details.done", portal=self.portal, fetched=done, errors=errors, status=status)
        return CrawlResult(pages=0, seen=done + errors, new=done, status=status, message=message)
