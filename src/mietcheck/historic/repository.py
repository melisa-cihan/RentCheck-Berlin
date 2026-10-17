"""SQLite storage for historic captures and the listings parsed from them."""

from __future__ import annotations

import json
import sqlite3
from pathlib import Path
from typing import Any

from mietcheck.historic.wayback import Capture
from mietcheck.storage.sqlite_repo import utcnow

SCHEMA = """
CREATE TABLE IF NOT EXISTS captures (
    source      TEXT NOT NULL,
    timestamp   TEXT NOT NULL,
    original    TEXT NOT NULL,
    digest      TEXT NOT NULL,
    length      INTEGER,
    status      TEXT NOT NULL DEFAULT 'pending',   -- pending | parsed | empty | failed
    n_listings  INTEGER,
    processed_at TEXT,
    PRIMARY KEY (source, digest)
);
CREATE INDEX IF NOT EXISTS ix_captures_status ON captures (source, status);

CREATE TABLE IF NOT EXISTS observations (
    source       TEXT NOT NULL,
    listing_id   TEXT NOT NULL,
    capture_ts   TEXT NOT NULL,
    capture_url  TEXT NOT NULL,
    fields_json  TEXT NOT NULL,
    PRIMARY KEY (source, listing_id, capture_ts)
);
"""


class HistoricRepository:
    """Queue of captures to process and the observations extracted from them."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self._conn = sqlite3.connect(path, timeout=30)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        """Close the connection."""
        self._conn.close()

    def enqueue(self, source: str, captures: list[Capture]) -> int:
        """Add captures not seen before; return how many were new."""
        with self._conn:
            before = self._conn.total_changes
            self._conn.executemany(
                """INSERT OR IGNORE INTO captures (source, timestamp, original, digest, length)
                   VALUES (?, ?, ?, ?, ?)""",
                [(source, c.timestamp, c.original, c.digest, c.length) for c in captures],
            )
            return self._conn.total_changes - before

    def purge_pending_without(self, source: str, must_contain: str) -> int:
        """Drop queued captures whose URL lacks ``must_contain``; return how many."""
        with self._conn:
            cursor = self._conn.execute(
                """DELETE FROM captures WHERE source = ? AND status = 'pending'
                   AND instr(lower(original), lower(?)) = 0""",
                (source, must_contain),
            )
        return cursor.rowcount

    def requeue(self, source: str, status: str) -> int:
        """Put processed captures with ``status`` back into the queue (e.g. after a new parser)."""
        with self._conn:
            cursor = self._conn.execute(
                "UPDATE captures SET status = 'pending' WHERE source = ? AND status = ?",
                (source, status),
            )
        return cursor.rowcount

    def pending(self, source: str, limit: int) -> list[Capture]:
        """Unprocessed captures, oldest first."""
        rows = self._conn.execute(
            """SELECT timestamp, original, digest, length FROM captures
               WHERE source = ? AND status = 'pending' ORDER BY timestamp LIMIT ?""",
            (source, limit),
        )
        return [Capture(**dict(r)) for r in rows]

    def save_result(
        self, source: str, capture: Capture, listings: list[dict[str, Any]], status: str
    ) -> None:
        """Store parsed listings and mark the capture processed."""
        with self._conn:
            self._conn.executemany(
                "INSERT OR IGNORE INTO observations VALUES (?, ?, ?, ?, ?)",
                [
                    (
                        source,
                        str(item["listing_id"]),
                        capture.timestamp,
                        capture.original,
                        json.dumps(item, ensure_ascii=False),
                    )
                    for item in listings
                ],
            )
            self._conn.execute(
                """UPDATE captures SET status = ?, n_listings = ?, processed_at = ?
                   WHERE source = ? AND digest = ?""",
                (status, len(listings), utcnow(), source, capture.digest),
            )

    def backup_to(self, target: Path) -> None:
        """Consistent online backup of the database file."""
        target.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(target) as dst:
            self._conn.backup(dst)

    def stats(self) -> dict[str, Any]:
        """Capture and observation counts per source and year."""
        captures = [
            dict(r)
            for r in self._conn.execute(
                """SELECT source, substr(timestamp, 1, 4) AS year, status, COUNT(*) AS n
                   FROM captures GROUP BY source, year, status ORDER BY source, year"""
            )
        ]
        listings = [
            dict(r)
            for r in self._conn.execute(
                """SELECT source, substr(capture_ts, 1, 4) AS year,
                          COUNT(DISTINCT listing_id) AS unique_listings, COUNT(*) AS observations
                   FROM observations GROUP BY source, year ORDER BY source, year"""
            )
        ]
        return {"captures": captures, "listings": listings}
