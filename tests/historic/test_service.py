from collections.abc import Iterator
from pathlib import Path

from mietcheck.historic.repository import HistoricRepository
from mietcheck.historic.service import HistoricService
from mietcheck.historic.wayback import Capture


class FakeWayback:
    def __init__(self, captures: list[Capture]) -> None:
        self._captures = captures

    def captures(self, url_prefix: str) -> Iterator[Capture]:
        return iter(self._captures)

    def fetch(self, capture: Capture) -> str:
        return "<html></html>"


def _capture(url: str, digest: str) -> Capture:
    return Capture(timestamp="20150101000000", original=url, digest=digest, length=30000)


def test_enumerate_keeps_only_matching_urls(tmp_path: Path) -> None:
    repo = HistoricRepository(tmp_path / "h.db")
    wayback = FakeWayback(
        [
            _capture("http://x/Suche/S-T/P-2/Wohnung-Miete/Berlin/Berlin", "a"),
            _capture("http://x/Suche/S-T/P-2/Haus-Kauf/Berlin/Berlin", "b"),
            _capture("http://x/Suche/S-T/P-2/Wohnung-Miete/Bayern/Muenchen", "c"),
        ]
    )
    service = HistoricService("immoscout", wayback, repo)  # type: ignore[arg-type]

    assert service.enumerate("x", "/Wohnung-Miete/Berlin/Berlin") == 1
    assert [c.digest for c in repo.pending("immoscout", 10)] == ["a"]
    repo.close()


def test_purge_removes_non_matching_pending(tmp_path: Path) -> None:
    repo = HistoricRepository(tmp_path / "h.db")
    repo.enqueue(
        "immoscout",
        [
            _capture("http://x/Wohnung-Miete/Berlin/Berlin", "a"),
            _capture("http://x/Haus-Kauf/Bremen", "b"),
        ],
    )

    assert repo.purge_pending_without("immoscout", "/wohnung-miete/berlin/berlin") == 1
    assert [c.digest for c in repo.pending("immoscout", 10)] == ["a"]
    repo.close()


class OfflineWayback(FakeWayback):
    def fetch(self, capture: Capture) -> str:
        return "<html><title>Internet Archive: Temporarily Offline</title></html>"


def test_archive_error_page_keeps_capture_pending(tmp_path: Path) -> None:
    repo = HistoricRepository(tmp_path / "h.db")
    repo.enqueue("immoscout", [_capture("http://x/Wohnung-Miete/Berlin/Berlin", "a")])
    service = HistoricService("immoscout", OfflineWayback([]), repo)  # type: ignore[arg-type]

    assert service.process(10) == 0
    assert len(repo.pending("immoscout", 10)) == 1
    repo.close()


class EmptyWayback(FakeWayback):
    def fetch(self, capture: Capture) -> str:
        return ""


def test_empty_capture_is_marked_and_does_not_block(tmp_path: Path) -> None:
    repo = HistoricRepository(tmp_path / "h.db")
    big = Capture(
        timestamp="20110101000000",
        original="http://x/Wohnung-Miete/Berlin/Berlin",
        digest="a",
        length=30000,
    )
    stub = Capture(
        timestamp="20100101000000",
        original="http://x/Wohnung-Miete/Berlin/Berlin",
        digest="b",
        length=361,
    )
    repo.enqueue("immoscout", [big, stub])
    service = HistoricService("immoscout", EmptyWayback([]), repo)  # type: ignore[arg-type]

    service.process(10)

    assert repo.pending("immoscout", 10) == []
    assert sum(s["n"] for s in repo.stats()["captures"] if s["status"] == "empty") == 2
    repo.close()
