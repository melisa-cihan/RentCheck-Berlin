"""Long-running collection loop used by the cluster deployment.

Each portal runs in its own thread with its own HTTP client and database connection, so a slow
portal (or a large detail backlog) never delays new-listing detection on the others.

Per portal, every ``cycle_minutes``: an incremental crawl of the newest pages, a full sweep when
due (refreshes ``last_seen`` for time-on-market), and a batch of detail pages. The main thread
writes ``status.json`` every minute and makes a daily database backup.
"""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

import structlog

from mietcheck.collector.service import CollectionService
from mietcheck.settings import CollectorSettings
from mietcheck.storage.sqlite_repo import ListingRepository, utcnow

log = structlog.get_logger(__name__)
FULL_SWEEP = "search_full"
STATUS_INTERVAL_S = 60
ERROR_PAUSE_S = 60


class PortalWorker:
    """Collection cadence for one portal."""

    def __init__(
        self, service: CollectionService, repo: ListingRepository, settings: CollectorSettings
    ) -> None:
        self._service = service
        self._repo = repo
        self._settings = settings

    def run_cycle(self) -> None:
        """Crawl (incremental or full) and fetch a batch of details."""
        if self._full_sweep_due():
            self._service.crawl(self._settings.full_sweep_max_pages, stop_when_known=False)
        else:
            self._service.crawl(self._settings.incremental_max_pages, stop_when_known=True)
        self._service.fetch_details(self._settings.details_per_cycle)

    def run_forever(self, stop: threading.Event) -> None:
        """Repeat cycles until ``stop`` is set; unexpected errors never kill the thread."""
        while not stop.is_set():
            started = time.monotonic()
            try:
                self.run_cycle()
            except Exception:
                log.exception("worker.cycle_failed", portal=self._service.portal)
                stop.wait(ERROR_PAUSE_S)
                continue
            remaining = self._settings.cycle_minutes * 60 - (time.monotonic() - started)
            stop.wait(max(remaining, 0))

    def _full_sweep_due(self) -> bool:
        last = self._repo.last_run_finished(self._service.portal, FULL_SWEEP)
        if last is None:
            return True
        age = datetime.now(UTC) - datetime.fromisoformat(last)
        return age >= timedelta(hours=self._settings.full_sweep_hours)


class CollectorLoop:
    """Starts one worker thread per portal and does housekeeping in the main thread."""

    def __init__(
        self,
        worker_factories: list[Callable[[], PortalWorker]],
        repo: ListingRepository,
        settings: CollectorSettings,
    ) -> None:
        self._worker_factories = worker_factories
        self._repo = repo
        self._settings = settings
        self._started_at = utcnow()
        self._stop = threading.Event()

    def run_forever(self) -> None:
        """Run until interrupted."""
        threads = [
            threading.Thread(target=self._run_worker, args=(factory,), daemon=True)
            for factory in self._worker_factories
        ]
        for thread in threads:
            thread.start()
        try:
            while not self._stop.is_set():
                self._backup_if_due()
                self.write_status()
                self._stop.wait(STATUS_INTERVAL_S)
        finally:
            self._stop.set()

    def _run_worker(self, factory: Callable[[], PortalWorker]) -> None:
        factory().run_forever(self._stop)

    def _backup_if_due(self) -> None:
        backup_dir = self._settings.resolve("backup_dir")
        backups = sorted(backup_dir.glob("mietcheck-*.db"))
        if backups:
            age_s = time.time() - backups[-1].stat().st_mtime
            if age_s < self._settings.backup_every_hours * 3600:
                return
        target = backup_dir / f"mietcheck-{datetime.now(UTC):%Y%m%d-%H%M}.db"
        self._repo.backup_to(target)
        for old in sorted(backup_dir.glob("mietcheck-*.db"))[: -self._settings.backup_keep]:
            old.unlink()
        # Readers open backups in WAL mode and leave -shm/-wal files behind; drop the ones whose
        # database is gone (also cleans up orphans from before this rule).
        for sidecar in backup_dir.glob("mietcheck-*.db-*"):
            database = sidecar.with_name(sidecar.name.rsplit("-", 1)[0])
            if sidecar.name.endswith(("-shm", "-wal")) and not database.exists():
                sidecar.unlink(missing_ok=True)
        log.info("backup.done", target=str(target))

    def write_status(self) -> dict[str, Any]:
        """Write ``status.json`` (atomically) and return its content."""
        cutoff = datetime.now(UTC) - timedelta(hours=self._settings.alert_no_new_hours)
        new_recent = self._repo.new_since(cutoff.isoformat(timespec="seconds"))
        running_long_enough = datetime.fromisoformat(self._started_at) < cutoff
        status = {
            "updated_at": utcnow(),
            "collector_started_at": self._started_at,
            "new_in_alert_window": new_recent,
            "alert_window_hours": self._settings.alert_no_new_hours,
            "alert_no_new_listings": running_long_enough and new_recent == 0,
            **self._repo.stats(),
        }
        if status["alert_no_new_listings"]:
            log.error("alert.no_new_listings", hours=self._settings.alert_no_new_hours)
        _atomic_write(self._settings.resolve("status_path"), status)
        return status


def _atomic_write(path: Path, content: dict[str, Any]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(content, indent=2, ensure_ascii=False), encoding="utf-8")
    tmp.replace(path)
