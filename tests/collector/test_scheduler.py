import json
import os
import threading
import time
from datetime import UTC, datetime, timedelta
from pathlib import Path

import pytest

from mietcheck.collector.models import ListingStub
from mietcheck.collector.scheduler import FULL_SWEEP, CollectorLoop, PortalWorker
from mietcheck.settings import CollectorSettings
from mietcheck.storage.sqlite_repo import ListingRepository


@pytest.fixture
def settings(tmp_path: Path) -> CollectorSettings:
    return CollectorSettings(
        db_path=tmp_path / "db.sqlite",
        status_path=tmp_path / "status.json",
        backup_dir=tmp_path / "backup",
        backup_keep=2,
        backup_every_hours=1,
        cycle_minutes=0,
        full_sweep_hours=6,
        incremental_max_pages=1,
        full_sweep_max_pages=50,
        details_per_cycle=7,
        alert_no_new_hours=6,
        portals=["fake"],
    )


class FakeService:
    portal = "fake"

    def __init__(self, fail: bool = False) -> None:
        self.calls: list[tuple[str, object, object]] = []
        self.fail = fail

    def crawl(self, max_pages: int, stop_when_known: bool) -> None:
        if self.fail:
            raise RuntimeError("portal down")
        self.calls.append(("crawl", max_pages, stop_when_known))

    def fetch_details(self, limit: int) -> None:
        self.calls.append(("details", limit, None))


def test_first_cycle_is_a_full_sweep(repo: ListingRepository, settings: CollectorSettings) -> None:
    service = FakeService()
    PortalWorker(service, repo, settings).run_cycle()  # type: ignore[arg-type]
    assert service.calls == [("crawl", 50, False), ("details", 7, None)]


def test_recent_full_sweep_means_incremental(
    repo: ListingRepository, settings: CollectorSettings
) -> None:
    repo.finish_run(repo.start_run("fake", FULL_SWEEP), status="ok")
    service = FakeService()
    PortalWorker(service, repo, settings).run_cycle()  # type: ignore[arg-type]
    assert service.calls[0] == ("crawl", 1, True)


def test_worker_survives_errors(
    repo: ListingRepository, settings: CollectorSettings, monkeypatch: pytest.MonkeyPatch
) -> None:
    stop = threading.Event()
    waits: list[float] = []

    def fake_wait(seconds: float) -> bool:
        waits.append(seconds)
        stop.set()
        return True

    monkeypatch.setattr(stop, "wait", fake_wait)
    PortalWorker(FakeService(fail=True), repo, settings).run_forever(stop)  # type: ignore[arg-type]
    assert waits == [60]  # paused after the error instead of crashing


def test_status_alerts_only_after_quiet_window(
    repo: ListingRepository, settings: CollectorSettings
) -> None:
    loop = CollectorLoop([], repo, settings)
    assert loop.write_status()["alert_no_new_listings"] is False  # just started
    loop._started_at = (datetime.now(UTC) - timedelta(hours=7)).isoformat(timespec="seconds")
    status = loop.write_status()
    assert status["alert_no_new_listings"] is True
    assert json.loads(settings.status_path.read_text())["alert_no_new_listings"] is True
    repo.upsert_seen([ListingStub(portal="fake", listing_id="1", url="u")], has_details=False)
    assert loop.write_status()["alert_no_new_listings"] is False


def test_backup_rotation(repo: ListingRepository, settings: CollectorSettings) -> None:
    backup_dir = settings.backup_dir
    backup_dir.mkdir()
    for stamp in ("20261001-0000", "20261002-0000"):
        old = backup_dir / f"mietcheck-{stamp}.db"
        old.touch()
        os.utime(old, (time.time() - 7200, time.time() - 7200))
        for suffix in ("-shm", "-wal"):
            (backup_dir / f"{old.name}{suffix}").touch()
    loop = CollectorLoop([], repo, settings)
    loop._backup_if_due()
    backups = sorted(backup_dir.glob("mietcheck-*.db"))
    assert len(backups) == 2 and backups[0].name == "mietcheck-20261002-0000.db"
    sidecars = sorted(p.name for p in backup_dir.glob("mietcheck-*.db-*"))
    assert sidecars == ["mietcheck-20261002-0000.db-shm", "mietcheck-20261002-0000.db-wal"]
    loop._backup_if_due()  # newest backup is fresh -> nothing happens
    assert len(sorted(backup_dir.glob("mietcheck-*.db"))) == 2
