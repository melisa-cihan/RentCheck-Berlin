import pandas as pd
import pytest

from mietcheck.analysis import time_on_market as tom
from mietcheck.analysis.time_on_market import (
    durations,
    kaplan_meier,
    median_days,
    time_on_market_report,
)

START = pd.Timestamp("2026-10-17T16:00", tz="UTC")


def _listing(first_h: float, last_h: float, **extra: object) -> dict[str, object]:
    return {
        "first_seen": START + pd.Timedelta(hours=first_h),
        "last_seen": START + pd.Timedelta(hours=last_h),
        "is_canonical": True,
        "portal": "immoscout",
        "category": "regular",
        "prob_class": "likely_over",
        **extra,
    }


def test_durations_drop_initial_stock_and_flag_offline() -> None:
    frame = pd.DataFrame(
        [
            _listing(0, 200),  # initial stock -> left out
            _listing(10, 58),  # gone two days later
            _listing(20, 200),  # still online at the snapshot (last_seen = max)
            _listing(30, 195),  # seen 5 h before the snapshot -> still online
        ]
    )
    data = durations(frame)
    assert len(data) == 3
    assert data["offline"].tolist() == [True, False, False]
    assert data["days"].iloc[0] == 2.0


def test_kaplan_meier_handles_censoring() -> None:
    days = pd.Series([1.0, 2.0, 2.0, 3.0, 4.0])
    offline = pd.Series([True, False, True, True, False])
    curve = kaplan_meier(days, offline).set_index("day")["survival"]
    assert curve[1.0] == pytest.approx(4 / 5)
    assert curve[2.0] == pytest.approx(4 / 5 * 3 / 4)  # 4 at risk, 1 event, 1 censored
    assert curve[3.0] == pytest.approx(4 / 5 * 3 / 4 * 1 / 2)
    assert median_days(kaplan_meier(days, offline)) == 3.0
    assert median_days(kaplan_meier(days, pd.Series([False] * 5))) is None


def test_report_groups_and_min_events(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(tom, "MIN_EVENTS", 2)
    rows = [_listing(0, 300)]  # stock
    rows += [_listing(10 + i, 10 + i + 24 * (i + 1)) for i in range(4)]  # 1-4 days, offline
    rows += [_listing(12, 300, prob_class="likely_compliant") for _ in range(2)]
    rows += [_listing(12, 60, category="furnished", prob_class=None)]
    report = time_on_market_report(pd.DataFrame(rows))
    by_class = {g["key"]: g for g in report["by_class"]}
    assert by_class["likely_over"]["offline"] == 4 and by_class["likely_over"]["median_days"] == 2.0
    assert by_class["likely_compliant"]["median_days"] is None  # no event yet
    assert {g["key"] for g in report["by_category"]} == {"regular", "furnished"}


def test_report_uses_only_the_portal_with_full_sweeps() -> None:
    rows = [_listing(0, 300), _listing(10, 34)]
    # Kleinanzeigen listings leave the visible result pages after days, not the market.
    rows += [_listing(10, 110, portal="kleinanzeigen") for _ in range(5)]
    report = time_on_market_report(pd.DataFrame(rows))
    assert report["n"] == 1 and report["offline"] == 1
    assert report["by_class"][0]["curve"][0] == {"day": 0, "survival": 1.0}
