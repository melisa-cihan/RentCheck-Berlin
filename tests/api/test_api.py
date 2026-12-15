"""Web API on fixture data produced by the real pipeline (no network, runs in CI)."""

import os
from collections.abc import Iterator

import pytest
from fastapi.testclient import TestClient

from mietcheck.api import app as api
from mietcheck.api.store import DataStore
from mietcheck.settings import PROJECT_ROOT, get_settings
from tests.fixtures import make_data_dir


@pytest.fixture(scope="module")
def client(tmp_path_factory: pytest.TempPathFactory) -> Iterator[TestClient]:
    dirs = make_data_dir(tmp_path_factory.mktemp("data"))
    base = get_settings()
    settings = base.model_copy(
        update={
            "paths": base.paths.model_copy(
                update={**dirs, "reference": PROJECT_ROOT / base.paths.reference}
            )
        }
    )
    original = api.store
    api.store = DataStore(settings)
    yield TestClient(api.app)
    api.store = original


@pytest.mark.parametrize(
    "url", ["/api/meta", "/api/summary", "/api/insights", "/api/features", "/api/methodology"]
)
def test_get_endpoints(client: TestClient, url: str) -> None:
    assert client.get(url).status_code == 200


def test_summary_counts(client: TestClient) -> None:
    summary = client.get("/api/summary").json()
    assert summary["listings"] == 4 and summary["assessed_regular"] == 2
    assert {len(v) for v in summary["ratio_quantiles"].values()} <= {0, 100}
    assert summary["excluded"] == {"Flat swap": 1}
    assert summary["collection"] is None  # no collection.json in the fixture
    regular = next(c for c in summary["categories"] if c["key"] == "regular")
    assert regular["n"] == {"likely_over": 1, "uncertain": 0, "likely_compliant": 1}


def test_listings_filter_sort_page(client: TestClient) -> None:
    body = client.get(
        "/api/listings", params={"category": "regular", "sort": "eur_m2", "order": "asc", "size": 1}
    ).json()
    assert body["total"] == 2 and len(body["rows"]) == 1
    assert body["rows"][0]["rent_cold"] == 500
    assert sum(body["status_counts"].values()) == body["total"]
    second = client.get(
        "/api/listings",
        params={"category": "regular", "sort": "eur_m2", "order": "asc", "size": 1, "page": 2},
    ).json()
    assert second["rows"][0]["rent_cold"] == 1500
    assert client.get("/api/listings", params={"q": "nirgendwo"}).json()["total"] == 0
    assert client.get("/api/listings", params={"area_min": 70}).json()["total"] == 0


def test_listing_detail_and_errors(client: TestClient) -> None:
    detail = client.get("/api/listings/immoscout/1").json()
    assert detail["listing"]["listing_id"] == "1"
    assert [d["listing_id"] for d in detail["duplicates"]] == ["1"]
    assert any(f["id"] == "kue_einbaukueche" for f in detail["features"])
    assert client.get("/api/listings/immoscout/does-not-exist").status_code == 404
    assert client.get("/api/listings", params={"sort": "url"}).status_code == 422


@pytest.mark.parametrize("level", ["bezirk", "bezirksregion"])
def test_map(client: TestClient, level: str) -> None:
    body = client.get(f"/api/map/{level}").json()
    features = body["geojson"]["features"]
    assert len(features) == 2
    mitte = features[0]["properties"]
    assert mitte["n"] == 2  # both regular flats lie in Mitte / Bezirksregion 011001
    assert mitte["share"] is None  # fewer than min_flats flats


def test_check(client: TestClient) -> None:
    body = {
        "street": "Teststraße",
        "number": "10",
        "plz": "10115",
        "area_m2": 60,
        "year_built": 1910,
        "rent_cold": 1500,
    }
    result = client.post("/api/check", json=body).json()
    assert result["verdict"] == "definitely_over" and result["geo"]["precision"] == "address"
    assert result["excess_min"] > 0
    assert client.post("/api/check", json={**body, "area_m2": 1}).status_code == 422


def test_csv_export_uses_filters_and_labels(client: TestClient) -> None:
    response = client.get("/api/listings.csv", params={"category": "regular"})
    lines = response.text.strip().splitlines()
    assert response.headers["content-type"].startswith("text/csv")
    assert lines[0].startswith("Listing,District,Class") and len(lines) == 3
    assert "likely over the limit" in response.text and "likely_over" not in response.text


def test_store_reloads_rewritten_file(client: TestClient) -> None:
    store = api.store
    first = store.listings()
    assert store.listings() is first  # cached while the file is unchanged
    stat = store.listings_path.stat()
    os.utime(store.listings_path, (stat.st_atime, stat.st_mtime + 10))
    assert store.listings() is not first


def test_model_report(client: TestClient) -> None:
    path = api.store.settings.paths.resolve("processed") / "model.json"
    path.unlink(missing_ok=True)
    assert client.get("/api/model").status_code == 404
    path.write_text('{"n": 3, "cv": [], "importance": [], "effects": []}')
    assert client.get("/api/model").json()["n"] == 3


def test_history_report(client: TestClient) -> None:
    path = api.store.settings.paths.resolve("processed") / "rent_history.json"
    assert client.get("/api/history").status_code == 404
    path.write_text('{"yearly": [], "bezirke": []}')
    assert client.get("/api/history").json() == {"yearly": [], "bezirke": []}


@pytest.mark.parametrize(
    ("url", "filename"),
    [
        ("/api/time-on-market", "time_on_market.json"),
        ("/api/mietspiegel-change", "mietspiegel_change.json"),
    ],
)
def test_analysis_reports(client: TestClient, url: str, filename: str) -> None:
    path = api.store.settings.paths.resolve("processed") / filename
    assert client.get(url).status_code == 404
    path.write_text('{"ok": true}')
    assert client.get(url).json() == {"ok": True}
