import json
from pathlib import Path

import pandas as pd
import pytest

from mietcheck.analysis.views import (
    COLUMN_GROUPS,
    PINNED,
    all_columns,
    assessed,
    class_shares,
    features_of,
    group_stats,
    load_listings,
    new_per_day,
    summary,
)


def _frame() -> pd.DataFrame:
    seen = pd.Timestamp("2026-10-10", tz="UTC")
    return pd.DataFrame(
        {
            "portal": ["immoscout", "kleinanzeigen", "immoscout", "immoscout"],
            "listing_id": ["1", "2", "3", "4"],
            "dup_cluster": ["a", "a", "b", "c"],
            "is_canonical": [True, False, True, True],
            "category": ["regular", "regular", "furnished", "regular"],
            "prob_class": ["likely_over", "likely_over", "uncertain", None],
            "bezirk": ["Mitte", "Mitte", "Pankow", "Pankow"],
            "rent_cold": [1200.0, 1200.0, 900.0, 800.0],
            "area_m2": [60.0, 60.0, 50.0, 40.0],
            "ovm_p50": [8.0, 8.0, 10.0, None],
            "plr_id": ["01100101", "01100101", None, None],
            "first_seen": [seen, seen + pd.Timedelta(days=1), seen, seen + pd.Timedelta(days=2)],
            "last_seen": [seen + pd.Timedelta(days=3)] * 4,
            "query_json": [
                json.dumps({"features": {"x": True, "y": False, "z": None}}),
                None,
                "",
                None,
            ],
        }
    )


@pytest.fixture
def frame(tmp_path) -> pd.DataFrame:
    path = tmp_path / "listings.parquet"
    _frame().to_parquet(path)
    return load_listings(path)


def test_derived_columns(frame: pd.DataFrame) -> None:
    row = frame.iloc[0]
    assert row["eur_m2"] == 20.0
    assert row["ratio_p50"] == 2.5
    assert row["excess_p50"] == pytest.approx(1200 - 1.1 * 8 * 60)
    assert row["bzr_id"] == "011001"


def test_manual_exclusion(tmp_path: Path) -> None:
    raw = _frame()
    raw["exclusion_reason"] = None
    raw.loc[0, ["portal", "listing_id"]] = ["kleinanzeigen", "3563654793"]
    raw.to_parquet(tmp_path / "x.parquet")
    frame = load_listings(tmp_path / "x.parquet")
    assert frame.loc[0, "exclusion_reason"] == "not in Berlin"
    assert list(assessed(frame)["listing_id"]) == ["3"]


def test_assessed_keeps_canonical_with_estimate(frame: pd.DataFrame) -> None:
    assert list(assessed(frame)["listing_id"]) == ["1", "3"]


def test_group_stats_and_min_n(frame: pd.DataFrame) -> None:
    stats = group_stats(assessed(frame), "bezirk")
    assert stats.loc["Mitte", "share"] == 1.0
    assert stats.loc["Pankow", "share"] == 0.0
    assert group_stats(assessed(frame), "bezirk", min_n=2).empty


def test_class_shares_fixed_order(frame: pd.DataFrame) -> None:
    shares = class_shares(assessed(frame))
    assert list(shares.index) == ["regular", "furnished", "temporary", "furnished_temporary"]
    assert shares.loc["regular", ("share", "likely_over")] == 1.0
    assert shares.loc["temporary", ("n", "uncertain")] == 0


def test_summary(frame: pd.DataFrame) -> None:
    result = summary(frame)
    assert result["listings"] == 4 and result["flats"] == 3
    assert result["assessed_regular"] == 1 and result["share_over"] == 1.0
    assert result["days"] == 4


def test_new_per_day_counts_flats_once(frame: pd.DataFrame) -> None:
    assert new_per_day(frame).to_dict() == {
        pd.Timestamp("2026-10-10").date(): 2,
        pd.Timestamp("2026-10-12").date(): 1,
    }


def test_features_of(frame: pd.DataFrame) -> None:
    assert features_of(frame.iloc[0]) == {"x": True, "y": False}
    assert features_of(frame.iloc[1]) == {} and features_of(frame.iloc[2]) == {}


def test_every_column_listed_once() -> None:
    keys = [c.key for c in all_columns()]
    assert len(keys) == len(set(keys))
    assert len(keys) == len(PINNED) + sum(len(g) for g in COLUMN_GROUPS.values())


def test_placeholders_become_unknown(tmp_path) -> None:  # type: ignore[no-untyped-def]
    path = tmp_path / "l.parquet"
    _frame().assign(ortsteil=["no_information", "Mitte", "", None]).to_parquet(path)
    assert load_listings(path)["ortsteil"].isna().tolist() == [True, False, True, True]
