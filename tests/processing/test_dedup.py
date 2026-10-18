from datetime import UTC, datetime

import pandas as pd

from mietcheck.processing.dedup import find_duplicates


def _row(portal: str, lid: str, **kw: object) -> dict[str, object]:
    base: dict[str, object] = {
        "portal": portal,
        "listing_id": lid,
        "plz": "10115",
        "street": "Teststraße",
        "area_m2": 60.0,
        "rooms": 2.0,
        "rent_cold": 1000.0,
        "rent_total": 1300.0,
        "geo_precision": "address",
        "lat": 52.53,
        "lon": 13.39,
        "has_description": True,
        "first_seen": datetime(2026, 10, 17, tzinfo=UTC),
        "last_seen": datetime(2026, 10, 18, tzinfo=UTC),
    }
    base.update(kw)
    return base


def test_cross_portal_duplicate_is_clustered() -> None:
    frame = pd.DataFrame(
        [
            _row("immoscout", "1"),
            _row(
                "kleinanzeigen",
                "2",
                area_m2=60.5,
                rent_cold=1010.0,
                street="Teststr.",
                geo_precision="plz",
                has_description=False,
            ),
            _row("immoscout", "3", area_m2=80.0),  # different size
            _row("immoscout", "4", rent_cold=1200.0),  # different price
            _row("immoscout", "5", street="Andere Straße"),  # different street
            _row("immoscout", "6", plz="10117"),  # different PLZ
            _row("immoscout", "7", lat=52.54),  # > 200 m away
        ]
    )
    out = find_duplicates(frame).set_index("listing_id")
    assert out.loc["1", "dup_cluster"] == out.loc["2", "dup_cluster"]
    assert out.loc["1", "dup_size"] == 2
    assert out.loc["1", "dup_portals"] == "immoscout,kleinanzeigen"
    assert out.loc["1", "is_canonical"] and not out.loc["2", "is_canonical"]  # more complete
    for lid in "34567":
        assert out.loc[lid, "dup_size"] == 1 and out.loc[lid, "is_canonical"]


def test_missing_cold_rent_falls_back_to_total_rent() -> None:
    frame = pd.DataFrame(
        [
            _row("immoscout", "1", rent_cold=None),
            _row("kleinanzeigen", "2", rent_cold=None, rent_total=1310.0),
        ]
    )
    out = find_duplicates(frame)
    assert out["dup_cluster"].nunique() == 1


def test_same_portal_units_online_together_stay_separate_but_reposts_merge() -> None:
    frame = pd.DataFrame(
        [
            _row("immoscout", "1"),
            _row("immoscout", "2"),  # identical unit of the same development, online together
            _row(
                "immoscout",
                "3",
                first_seen=datetime(2026, 11, 1, tzinfo=UTC),
                last_seen=datetime(2026, 11, 5, tzinfo=UTC),
            ),  # repost after "1" went offline
        ]
    )
    out = find_duplicates(frame).set_index("listing_id")
    assert out.loc["1", "dup_cluster"] != out.loc["2", "dup_cluster"]
    assert out.loc["3", "dup_cluster"] in {out.loc["1", "dup_cluster"], out.loc["2", "dup_cluster"]}
