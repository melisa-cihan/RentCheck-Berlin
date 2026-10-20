"""Was the collection continuous? Gaps in the collector's run log, per portal.

Every portal starts a search run every ``cycle_minutes``. A gap is a stretch longer than
``GAP_FACTOR`` cycles without a run start (cluster restart, node drain, portal outage).
"""

from __future__ import annotations

import sqlite3
from itertools import pairwise
from pathlib import Path
from typing import Any

import pandas as pd

GAP_FACTOR = 3
SEARCH_KINDS = ("search_incremental", "search_full")


def read_runs(db_path: Path) -> pd.DataFrame:
    """Search runs (portal, start, status) from a collector database."""
    with sqlite3.connect(f"file:{db_path}?mode=ro", uri=True) as conn:
        frame = pd.read_sql_query(
            "SELECT portal, kind, started_at, status FROM runs WHERE kind IN (?, ?)",
            conn,
            params=SEARCH_KINDS,
        )
    frame["started_at"] = pd.to_datetime(frame["started_at"], utc=True, format="ISO8601")
    return frame


def collection_gaps(runs: pd.DataFrame, portals: list[str], cycle_minutes: float) -> pd.DataFrame:
    """Gaps per active portal: start, end and length in hours (empty when continuous)."""
    threshold = pd.Timedelta(minutes=GAP_FACTOR * cycle_minutes)
    rows = []
    for portal in portals:
        starts = sorted(runs.loc[runs["portal"] == portal, "started_at"])
        for before, after in pairwise(starts):
            if after - before > threshold:
                rows.append(
                    {
                        "portal": portal,
                        "start": before,
                        "end": after,
                        "hours": (after - before).total_seconds() / 3600,
                    }
                )
    return pd.DataFrame(rows, columns=["portal", "start", "end", "hours"])


def coverage_report(runs: pd.DataFrame, portals: list[str], cycle_minutes: float) -> dict[str, Any]:
    """Collection period, share of time covered and the list of gaps (JSON-ready)."""
    active = runs[runs["portal"].isin(portals)]
    if active.empty:
        return {"start": None, "end": None, "coverage": None, "gaps": []}
    start, end = active["started_at"].min(), active["started_at"].max()
    gaps = collection_gaps(runs, portals, cycle_minutes)
    span_hours = max((end - start).total_seconds() / 3600, 1e-9)
    worst = gaps.groupby("portal")["hours"].sum().max() if len(gaps) else 0.0
    return {
        "start": start.isoformat(),
        "end": end.isoformat(),
        "coverage": 1 - float(worst) / span_hours,
        "gap_threshold_minutes": GAP_FACTOR * cycle_minutes,
        "gaps": [
            {**row, "start": row["start"].isoformat(), "end": row["end"].isoformat()}
            for row in gaps.to_dict("records")
        ],
    }
