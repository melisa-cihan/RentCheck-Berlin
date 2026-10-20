import json
import sqlite3
from pathlib import Path

import pandas as pd
import pytest

from mietcheck.analysis import history
from mietcheck.analysis.history import (
    by_bezirk,
    combine,
    history_report,
    load_historic,
    ortsteil_from_address,
    yearly,
)


@pytest.mark.parametrize(
    ("address", "expected"),
    [
        ("Weichselstr. 9, Friedrichshain (Friedrichshain), Berlin", "Friedrichshain"),
        ("Rudow (Neukölln), Berlin", "Rudow"),
        ("BerlinMitte (Mitte), Berlin", "Mitte"),
        ("Treptow (Treptow), Berlin", "Alt-Treptow"),
        ("", None),
        (None, None),
        (float("nan"), None),
    ],
)
def test_ortsteil_from_address(address: object, expected: str | None) -> None:
    assert ortsteil_from_address(address) == expected


def test_load_historic_keeps_first_observation_per_year(tmp_path: Path) -> None:
    db = tmp_path / "historic.db"
    conn = sqlite3.connect(db)
    conn.execute(
        "CREATE TABLE observations (source, listing_id, capture_ts, capture_url, fields_json)"
    )
    rows = [
        (
            "1",
            "20150101000000",
            {"rent_cold": 500, "area_m2": 50, "address": "Mitte (Mitte), Berlin"},
        ),
        (
            "1",
            "20150601000000",
            {"rent_cold": 450, "area_m2": 50, "address": "Mitte (Mitte), Berlin"},
        ),
        ("1", "20160101000000", {"rent_cold": 600, "area_m2": 50, "address": None}),
    ]
    conn.executemany(
        "INSERT INTO observations VALUES ('immoscout', ?, ?, 'u', ?)",
        [(i, ts, json.dumps(f)) for i, ts, f in rows],
    )
    conn.commit()
    conn.close()
    frame = load_historic(db).set_index("year")
    assert frame.loc["2015", "rent_cold"] == 500  # first observation of 2015
    assert frame.loc["2015", "ortsteil"] == "Mitte"
    assert pd.isna(frame.loc["2016", "ortsteil"])


def _both(monkeypatch: pytest.MonkeyPatch) -> pd.DataFrame:
    monkeypatch.setattr(history, "MIN_YEAR_LISTINGS", 2)
    monkeypatch.setattr(history, "MIN_GROUP", 2)
    then = pd.DataFrame(
        {
            "listing_id": list("abcde"),
            "year": ["2015"] * 5,
            "rent_cold": [400, 500, 600, 1, 800],  # "1" is a typo and is dropped
            "area_m2": [50.0] * 5,
            "rooms": 2.0,
            "ortsteil": ["Mitte", "Mitte", "Rudow", "Mitte", "Rudow"],
        }
    )
    now = pd.DataFrame(
        {
            "listing_id": list("vwxyz"),
            "portal": ["immoscout"] * 4 + ["kleinanzeigen"],
            "category": ["regular", "furnished", "regular", "excluded", "regular"],
            "rent_cold": [1000, 1100, 900, 5000, 700],
            "area_m2": [50.0] * 5,
            "bezirk": ["Mitte", "Mitte", "Neukölln", "Mitte", "Neukölln"],
        }
    )
    return combine(then, now, {"Mitte": "Mitte", "Rudow": "Neukölln"})


def test_combine_compares_like_with_like(monkeypatch: pytest.MonkeyPatch) -> None:
    both = _both(monkeypatch)
    assert sorted(both["year"].unique()) == ["2015", "2026"]
    now = both[both["year"] == "2026"]
    assert len(now) == 3  # ImmoScout only, excluded listings dropped
    assert both["eur_m2"].between(*history.EUR_M2_RANGE).all()


def test_yearly_and_bezirk_change(monkeypatch: pytest.MonkeyPatch) -> None:
    both = _both(monkeypatch)
    years = yearly(both).set_index("year")
    assert years.loc["2015", "median"] == 11.0 and years.loc["2026", "median"] == 20.0
    change = by_bezirk(both, "2015").set_index("bezirk")
    assert change.loc["Mitte", "change"] == pytest.approx(21 / 9 - 1)
    assert "Neukölln" not in change.index  # one current listing < MIN_GROUP
    report = history_report(both)
    assert report["base_year"] == "2015" and len(report["bezirke"]) == 1
