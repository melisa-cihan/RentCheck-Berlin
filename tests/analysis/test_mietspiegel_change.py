from pathlib import Path

import pandas as pd
import pytest

from mietcheck.analysis.mietspiegel_change import cell_means, change_report
from mietcheck.domain.models import FlatQuery, Region, Wohnlage
from mietcheck.reference.loader import load_table

REFERENCE = Path(__file__).resolve().parents[2] / "data" / "reference"


@pytest.fixture(scope="module")
def tables():  # type: ignore[no-untyped-def]
    return load_table(REFERENCE / "mietspiegel_2024.csv"), load_table(
        REFERENCE / "mietspiegel_2026.csv"
    )


def _query(year: int, wohnlagen: set[Wohnlage]) -> str:
    return FlatQuery(
        area_m2=60,
        year_min=year,
        year_max=year,
        wohnlagen=frozenset(wohnlagen),
        regions=frozenset({Region.WEST}),
    ).model_dump_json()


def test_only_unambiguous_flats_built_before_2023(tables) -> None:  # type: ignore[no-untyped-def]
    flats = pd.DataFrame(
        {
            "listing_id": ["a", "b", "c", "d"],
            "query_json": [
                _query(1910, {Wohnlage.MITTEL}),
                _query(1910, {Wohnlage.MITTEL, Wohnlage.GUT}),  # two cells -> skipped
                _query(2023, {Wohnlage.MITTEL}),  # not in the 2024 table -> skipped
                None,
            ],
        }
    )
    means = cell_means(flats, *tables).set_index("listing_id")
    assert list(means.index) == ["a"]
    old = tables[0]
    assert means.loc["a", "old"] == next(
        c.mean
        for c in old.cells
        if c.wohnlage == Wohnlage.MITTEL and c.period == "bis 1918" and c.matches_area(60)
    )


def test_report(tables) -> None:  # type: ignore[no-untyped-def]
    flats = pd.DataFrame(
        {
            "listing_id": ["a", "b"],
            "query_json": [_query(1910, {Wohnlage.MITTEL}), _query(1960, {Wohnlage.GUT})],
        }
    )
    report = change_report(flats, *tables)
    assert report["editions"] == [2024, 2026] and report["overall"]["n"] == 2
    assert set(report["by_wohnlage"]) == {"mittel", "gut"}
