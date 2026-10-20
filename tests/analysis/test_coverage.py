from pathlib import Path

import pandas as pd
import pytest

from mietcheck.analysis.coverage import collection_gaps, coverage_report, read_runs
from mietcheck.storage.sqlite_repo import ListingRepository


def _runs(portal: str, minutes: list[int]) -> pd.DataFrame:
    base = pd.Timestamp("2026-10-17T16:00", tz="UTC")
    return pd.DataFrame(
        {
            "portal": portal,
            "kind": "search_incremental",
            "started_at": [base + pd.Timedelta(minutes=m) for m in minutes],
            "status": "ok",
        }
    )


def test_gap_longer_than_three_cycles_is_reported() -> None:
    runs = pd.concat([_runs("a", [0, 15, 30, 150, 165]), _runs("b", [0, 15, 30, 45])])
    gaps = collection_gaps(runs, ["a", "b"], cycle_minutes=15)
    assert len(gaps) == 1
    assert gaps.iloc[0]["portal"] == "a" and gaps.iloc[0]["hours"] == 2.0


def test_coverage_report() -> None:
    runs = pd.concat([_runs("a", [0, 15, 135, 150, 600]), _runs("old", [0, 1000])])
    report = coverage_report(runs, ["a"], cycle_minutes=15)
    assert report["coverage"] == pytest.approx(1 - (2 + 7.5) / 10)  # gaps 15->135, 150->600
    assert len(report["gaps"]) == 2 and report["gap_threshold_minutes"] == 45
    assert coverage_report(runs, ["missing"], 15)["coverage"] is None


def test_read_runs_from_database(tmp_path: Path) -> None:
    repo = ListingRepository(tmp_path / "db.sqlite")
    for kind in ("search_incremental", "details", "search_full"):
        repo.finish_run(repo.start_run("a", kind), status="ok")
    repo.close()
    runs = read_runs(tmp_path / "db.sqlite")
    assert sorted(runs["kind"]) == ["search_full", "search_incremental"]
    assert str(runs["started_at"].dt.tz) == "UTC"
