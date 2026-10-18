"""Web API on the local processed data (skipped without data)."""

from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
NEEDED = [
    ROOT / "data" / "processed" / "listings.parquet",
    ROOT / "data" / "interim" / "geo" / "addresses_2026.parquet",
    ROOT / "data" / "raw" / "geo" / "bezirke.geojson",
]
pytestmark = pytest.mark.skipif(
    not all(p.exists() for p in NEEDED), reason="needs processed listings and geo data"
)


@pytest.fixture(scope="module")
def client():  # type: ignore[no-untyped-def]
    from fastapi.testclient import TestClient

    from mietcheck.api.app import app

    return TestClient(app)


@pytest.mark.parametrize(
    "url", ["/api/meta", "/api/summary", "/api/insights", "/api/features", "/api/methodology"]
)
def test_get_endpoints(client, url: str) -> None:  # type: ignore[no-untyped-def]
    assert client.get(url).status_code == 200


def test_listings_filter_sort_page(client) -> None:  # type: ignore[no-untyped-def]
    body = client.get(
        "/api/listings", params={"category": "regular", "sort": "eur_m2", "order": "asc", "size": 5}
    ).json()
    rows = body["rows"]
    assert len(rows) == 5 and body["total"] >= 5
    assert all(r["category"] == "regular" for r in rows)
    assert [r["eur_m2"] for r in rows] == sorted(r["eur_m2"] for r in rows)
    assert sum(body["status_counts"].values()) == body["total"]


def test_listing_detail_and_errors(client) -> None:  # type: ignore[no-untyped-def]
    row = client.get("/api/listings", params={"size": 1}).json()["rows"][0]
    detail = client.get(f"/api/listings/{row['portal']}/{row['listing_id']}").json()
    assert detail["listing"]["listing_id"] == row["listing_id"]
    assert any(d["listing_id"] == row["listing_id"] for d in detail["duplicates"])
    assert client.get("/api/listings/immoscout/does-not-exist").status_code == 404
    assert client.get("/api/listings", params={"sort": "url"}).status_code == 422


def test_map_has_every_bezirk(client) -> None:  # type: ignore[no-untyped-def]
    features = client.get("/api/map/bezirk").json()["geojson"]["features"]
    assert len(features) == 12
    assert all({"id", "name", "n", "share", "ratio"} <= f["properties"].keys() for f in features)


def test_check(client) -> None:  # type: ignore[no-untyped-def]
    body = {
        "street": "Holzmannstraße",
        "number": "10",
        "plz": "12099",
        "area_m2": 60,
        "year_built": 1910,
        "rent_cold": 1500,
    }
    result = client.post("/api/check", json=body).json()
    assert result["verdict"] == "definitely_over" and result["geo"]["precision"] == "address"
    assert client.post("/api/check", json={**body, "area_m2": 1}).status_code == 422


def test_csv_export_uses_filters_and_labels(client) -> None:  # type: ignore[no-untyped-def]
    response = client.get("/api/listings.csv", params={"category": "regular", "size": 1})
    lines = response.text.strip().splitlines()
    assert response.headers["content-type"].startswith("text/csv")
    total = client.get("/api/listings", params={"category": "regular"}).json()["total"]
    assert lines[0].startswith("Inserat,Bezirk,Einordnung") and len(lines) >= total + 1
    assert "wahrscheinlich" in response.text and "likely_over" not in response.text
