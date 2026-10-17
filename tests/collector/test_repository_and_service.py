from collections.abc import Callable

import httpx

from mietcheck.collector.base import PortalAdapter
from mietcheck.collector.errors import PortalBlockedError
from mietcheck.collector.http import PoliteClient
from mietcheck.collector.models import ListingDetail, ListingStub, SearchPage
from mietcheck.collector.service import CollectionService
from mietcheck.storage.sqlite_repo import ListingRepository


def _stub(listing_id: str, price: float = 1000.0) -> ListingStub:
    return ListingStub(
        portal="fake", listing_id=listing_id, url=f"u/{listing_id}", summary={"price": price}
    )


class FakeAdapter(PortalAdapter):
    name = "fake"

    def __init__(self, pages: list[list[ListingStub]], block_details: bool = False) -> None:
        self._pages = pages
        self._block = block_details
        self.requested: list[int] = []

    def search_page(self, page: int) -> SearchPage:
        self.requested.append(page)
        stubs = self._pages[page - 1] if page <= len(self._pages) else []
        return SearchPage(stubs=stubs, total_pages=len(self._pages))

    def fetch_detail(self, stub: ListingStub) -> ListingDetail:
        if self._block:
            raise PortalBlockedError("captcha")
        return ListingDetail(portal="fake", listing_id=stub.listing_id, content={"ok": True})


def test_upsert_counts_new_and_tracks_price_changes(repo: ListingRepository) -> None:
    assert repo.upsert_seen([_stub("1"), _stub("2")], has_details=True) == 2
    assert repo.upsert_seen([_stub("1", price=900.0)], has_details=True) == 0

    changes = repo._conn.execute(
        "SELECT COUNT(*) FROM summary_changes WHERE listing_id = '1'"
    ).fetchone()[0]
    times_seen = repo._conn.execute(
        "SELECT times_seen FROM listings WHERE listing_id = '1'"
    ).fetchone()[0]
    assert changes == 2
    assert times_seen == 2


def test_incremental_crawl_stops_at_first_known_page(repo: ListingRepository) -> None:
    pages = [[_stub("1")], [_stub("2")], [_stub("3")]]
    repo.upsert_seen(pages[1], has_details=True)
    adapter = FakeAdapter(pages)

    result = CollectionService(adapter, repo).crawl(10, stop_when_known=True)

    assert adapter.requested == [1, 2]
    assert result.new == 1


def test_full_crawl_walks_all_pages(repo: ListingRepository) -> None:
    adapter = FakeAdapter([[_stub("1")], [_stub("2")], [_stub("3")]])
    result = CollectionService(adapter, repo).crawl(10, stop_when_known=False)
    assert adapter.requested == [1, 2, 3]
    assert (result.new, result.status) == (3, "ok")


def test_details_fetched_once_and_stored(repo: ListingRepository) -> None:
    service = CollectionService(FakeAdapter([[_stub("1"), _stub("2")]]), repo)
    service.crawl(1, stop_when_known=False)

    assert service.fetch_details(10).new == 2
    assert service.fetch_details(10).new == 0
    assert repo.load_detail("fake", "1") == {"ok": True}


def test_blocked_details_stop_run_and_keep_pending(repo: ListingRepository) -> None:
    service = CollectionService(FakeAdapter([[_stub("1")]], block_details=True), repo)
    service.crawl(1, stop_when_known=False)

    assert service.fetch_details(10).status == "blocked"
    assert len(repo.pending_details("fake", 10)) == 1


def test_polite_client_raises_on_block(make_client: Callable[..., PoliteClient]) -> None:
    client = make_client(lambda r: httpx.Response(403, text="captcha"))
    try:
        client.get("https://example.org")
    except PortalBlockedError:
        return
    raise AssertionError("expected PortalBlockedError")


def test_backup_creates_readable_copy(repo: ListingRepository, tmp_path) -> None:  # type: ignore[no-untyped-def]
    repo.upsert_seen([_stub("1")], has_details=False)
    target = tmp_path / "backup" / "copy.db"
    repo.backup_to(target)
    copy = ListingRepository(target)
    assert copy.stats()["portals"]["fake"]["listings"] == 1
    copy.close()
