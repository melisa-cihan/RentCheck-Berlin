"""SQLite repository for collected listings.

Tables:
    listings       one row per (portal, listing_id) with first/last seen and latest summary
    summary_changes every distinct summary a listing had (price cuts, edits)
    details        detail-page content, fetched once per listing
    runs           one row per search/detail run, for monitoring and gap analysis
"""

from __future__ import annotations

import gzip
import hashlib
import json
import sqlite3
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Any

from mietcheck.collector.models import ListingDetail, ListingStub

SCHEMA = """
CREATE TABLE IF NOT EXISTS listings (
    portal          TEXT NOT NULL,
    listing_id      TEXT NOT NULL,
    url             TEXT NOT NULL,
    first_seen      TEXT NOT NULL,
    last_seen       TEXT NOT NULL,
    times_seen      INTEGER NOT NULL DEFAULT 1,
    summary_hash    TEXT NOT NULL,
    summary_json    TEXT NOT NULL,
    detail_status   TEXT NOT NULL,          -- pending | done | failed | not_applicable
    detail_attempts INTEGER NOT NULL DEFAULT 0,
    PRIMARY KEY (portal, listing_id)
);
CREATE INDEX IF NOT EXISTS ix_listings_detail ON listings (portal, detail_status);
CREATE INDEX IF NOT EXISTS ix_listings_first_seen ON listings (first_seen);

CREATE TABLE IF NOT EXISTS summary_changes (
    portal       TEXT NOT NULL,
    listing_id   TEXT NOT NULL,
    observed_at  TEXT NOT NULL,
    summary_hash TEXT NOT NULL,
    summary_json TEXT NOT NULL,
    PRIMARY KEY (portal, listing_id, summary_hash)
);

CREATE TABLE IF NOT EXISTS details (
    portal       TEXT NOT NULL,
    listing_id   TEXT NOT NULL,
    fetched_at   TEXT NOT NULL,
    content_gz   BLOB NOT NULL,
    PRIMARY KEY (portal, listing_id)
);

CREATE TABLE IF NOT EXISTS runs (
    id           INTEGER PRIMARY KEY AUTOINCREMENT,
    portal       TEXT NOT NULL,
    kind         TEXT NOT NULL,              -- search_incremental | search_full | details
    started_at   TEXT NOT NULL,
    finished_at  TEXT,
    pages        INTEGER NOT NULL DEFAULT 0,
    seen         INTEGER NOT NULL DEFAULT 0,
    new          INTEGER NOT NULL DEFAULT 0,
    errors       INTEGER NOT NULL DEFAULT 0,
    status       TEXT NOT NULL DEFAULT 'running',  -- running | ok | blocked | failed
    message      TEXT
);
"""

MAX_DETAIL_ATTEMPTS = 3


def utcnow() -> str:
    """Current UTC time as ISO-8601 string (seconds precision)."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def _summary_hash(summary: dict[str, Any]) -> str:
    payload = json.dumps(summary, sort_keys=True, ensure_ascii=False)
    return hashlib.sha1(payload.encode()).hexdigest()[:16]


class ListingRepository:
    """All reads and writes of collected listings go through this class."""

    def __init__(self, path: Path) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        self.path = path
        self._conn = sqlite3.connect(path, timeout=30)
        self._conn.row_factory = sqlite3.Row
        self._conn.execute("PRAGMA journal_mode=WAL")
        self._conn.executescript(SCHEMA)

    def close(self) -> None:
        """Close the database connection."""
        self._conn.close()

    @contextmanager
    def _tx(self) -> Iterator[sqlite3.Connection]:
        with self._conn:
            yield self._conn

    # --- listings -------------------------------------------------------------------------

    def upsert_seen(self, stubs: Iterable[ListingStub], has_details: bool) -> int:
        """Insert new listings, refresh ``last_seen`` of known ones; return number of new rows."""
        now = utcnow()
        new = 0
        detail_status = "pending" if has_details else "not_applicable"
        with self._tx() as conn:
            for stub in stubs:
                summary_json = json.dumps(stub.summary, ensure_ascii=False, sort_keys=True)
                digest = _summary_hash(stub.summary)
                cursor = conn.execute(
                    """INSERT INTO listings (portal, listing_id, url, first_seen, last_seen,
                           summary_hash, summary_json, detail_status)
                       VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                       ON CONFLICT (portal, listing_id) DO UPDATE SET
                           last_seen = excluded.last_seen,
                           times_seen = times_seen + 1,
                           summary_hash = excluded.summary_hash,
                           summary_json = excluded.summary_json
                       RETURNING times_seen""",
                    (
                        stub.portal,
                        stub.listing_id,
                        stub.url,
                        now,
                        now,
                        digest,
                        summary_json,
                        detail_status,
                    ),
                )
                if cursor.fetchone()[0] == 1:
                    new += 1
                conn.execute(
                    """INSERT OR IGNORE INTO summary_changes VALUES (?, ?, ?, ?, ?)""",
                    (stub.portal, stub.listing_id, now, digest, summary_json),
                )
        return new

    def known_ids(self, portal: str, listing_ids: Iterable[str]) -> set[str]:
        """Return which of ``listing_ids`` are already stored."""
        ids = list(listing_ids)
        if not ids:
            return set()
        placeholders = ",".join("?" * len(ids))
        rows = self._conn.execute(
            f"SELECT listing_id FROM listings WHERE portal = ? AND listing_id IN ({placeholders})",
            (portal, *ids),
        )
        return {row[0] for row in rows}

    def pending_details(self, portal: str, limit: int) -> list[ListingStub]:
        """Listings whose detail page still has to be fetched, newest first."""
        rows = self._conn.execute(
            """SELECT portal, listing_id, url, summary_json FROM listings
               WHERE portal = ? AND detail_status = 'pending'
               ORDER BY first_seen DESC LIMIT ?""",
            (portal, limit),
        )
        return [
            ListingStub(
                portal=r["portal"],
                listing_id=r["listing_id"],
                url=r["url"],
                summary=json.loads(r["summary_json"]),
            )
            for r in rows
        ]

    def save_detail(self, detail: ListingDetail) -> None:
        """Store detail content (gzip-compressed JSON) and mark the listing done."""
        blob = gzip.compress(json.dumps(detail.content, ensure_ascii=False).encode())
        with self._tx() as conn:
            conn.execute(
                "INSERT OR REPLACE INTO details VALUES (?, ?, ?, ?)",
                (detail.portal, detail.listing_id, utcnow(), blob),
            )
            conn.execute(
                """UPDATE listings SET detail_status = 'done', detail_attempts = detail_attempts + 1
                   WHERE portal = ? AND listing_id = ?""",
                (detail.portal, detail.listing_id),
            )

    def mark_detail_failed(self, portal: str, listing_id: str) -> None:
        """Count a failed detail attempt; give up after ``MAX_DETAIL_ATTEMPTS``."""
        with self._tx() as conn:
            conn.execute(
                """UPDATE listings SET
                       detail_attempts = detail_attempts + 1,
                       detail_status = CASE WHEN detail_attempts + 1 >= ?
                                            THEN 'failed' ELSE 'pending' END
                   WHERE portal = ? AND listing_id = ?""",
                (MAX_DETAIL_ATTEMPTS, portal, listing_id),
            )

    def reset_details(self, portal: str, listing_ids: list[str]) -> int:
        """Mark details of ``listing_ids`` as pending again (e.g. after a parser fix)."""
        with self._tx() as conn:
            conn.executemany(
                """UPDATE listings SET detail_status = 'pending', detail_attempts = 0
                   WHERE portal = ? AND listing_id = ?""",
                [(portal, i) for i in listing_ids],
            )
        return len(listing_ids)

    def incomplete_details(self, portal: str, required_key: str) -> list[str]:
        """Listing ids whose stored detail content has an empty ``required_key``."""
        rows = self._conn.execute(
            "SELECT listing_id, content_gz FROM details WHERE portal = ?", (portal,)
        )
        return [
            listing_id
            for listing_id, blob in rows
            if not json.loads(gzip.decompress(blob)).get(required_key)
        ]

    def load_detail(self, portal: str, listing_id: str) -> dict[str, Any] | None:
        """Return stored detail content, or ``None``."""
        row = self._conn.execute(
            "SELECT content_gz FROM details WHERE portal = ? AND listing_id = ?",
            (portal, listing_id),
        ).fetchone()
        return json.loads(gzip.decompress(row[0])) if row else None

    # --- runs -----------------------------------------------------------------------------

    def start_run(self, portal: str, kind: str) -> int:
        """Open a run record and return its id."""
        with self._tx() as conn:
            cursor = conn.execute(
                "INSERT INTO runs (portal, kind, started_at) VALUES (?, ?, ?)",
                (portal, kind, utcnow()),
            )
        return int(cursor.lastrowid or 0)

    def finish_run(
        self,
        run_id: int,
        *,
        status: str,
        pages: int = 0,
        seen: int = 0,
        new: int = 0,
        errors: int = 0,
        message: str | None = None,
    ) -> None:
        """Close a run record with its counters."""
        with self._tx() as conn:
            conn.execute(
                """UPDATE runs SET finished_at = ?, status = ?, pages = ?, seen = ?, new = ?,
                       errors = ?, message = ? WHERE id = ?""",
                (utcnow(), status, pages, seen, new, errors, message, run_id),
            )

    def last_run_finished(self, portal: str, kind: str) -> str | None:
        """Finish time of the latest successful run of ``kind``."""
        row = self._conn.execute(
            """SELECT MAX(finished_at) FROM runs
               WHERE portal = ? AND kind = ? AND status = 'ok'""",
            (portal, kind),
        ).fetchone()
        return row[0] if row else None

    # --- monitoring -----------------------------------------------------------------------

    def stats(self) -> dict[str, Any]:
        """Counts per portal for the status file."""
        day_ago = (datetime.now(UTC) - timedelta(days=1)).isoformat(timespec="seconds")
        per_portal = {
            r["portal"]: dict(r)
            for r in self._conn.execute(
                """SELECT portal, COUNT(*) AS listings,
                       SUM(detail_status = 'done') AS details_done,
                       SUM(detail_status = 'pending') AS details_pending,
                       SUM(detail_status = 'failed') AS details_failed,
                       MAX(first_seen) AS newest_first_seen,
                       SUM(first_seen >= ?) AS new_last_24h
                   FROM listings GROUP BY portal""",
                (day_ago,),
            )
        }
        last_runs = {
            f"{r['portal']}/{r['kind']}": dict(r)
            for r in self._conn.execute(
                """SELECT portal, kind, status, finished_at, pages, seen, new, errors, message
                   FROM runs WHERE id IN (SELECT MAX(id) FROM runs GROUP BY portal, kind)"""
            )
        }
        return {"portals": per_portal, "last_runs": last_runs}

    def new_since(self, iso_ts: str) -> int:
        """Number of listings first seen at or after ``iso_ts``."""
        row = self._conn.execute(
            "SELECT COUNT(*) FROM listings WHERE first_seen >= ?", (iso_ts,)
        ).fetchone()
        return int(row[0])

    def backup_to(self, target: Path) -> None:
        """Consistent online backup of the database file."""
        target.parent.mkdir(parents=True, exist_ok=True)
        with sqlite3.connect(target) as dst:
            self._conn.backup(dst)
