"""CLI commands on temporary data directories (no network)."""

import json
from pathlib import Path

import pandas as pd
import pytest
from typer.testing import CliRunner

from mietcheck import cli
from mietcheck.collector.base import PortalAdapter
from mietcheck.collector.models import ListingDetail, ListingStub, SearchPage
from mietcheck.settings import PROJECT_ROOT, Settings, get_settings
from mietcheck.storage.sqlite_repo import ListingRepository

runner = CliRunner()
DESCRIPTION = "Helle Altbauwohnung mit Einbauküche, Balkon und Dielenboden. " * 3


class CliFakeAdapter(PortalAdapter):
    name = "fake"

    def __init__(self, client: object) -> None:
        self.client = client

    def search_page(self, page: int) -> SearchPage:
        stubs = [ListingStub(portal="fake", listing_id=f"{page}-{i}", url="u") for i in range(3)]
        return SearchPage(stubs=stubs if page == 1 else [], total_pages=1)

    def fetch_detail(self, stub: ListingStub) -> ListingDetail:
        return ListingDetail(portal="fake", listing_id=stub.listing_id, content={"details": {}})


@pytest.fixture
def settings(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Settings:
    base = get_settings()
    custom = base.model_copy(
        update={
            "paths": base.paths.model_copy(
                update={
                    "raw": tmp_path / "raw",
                    "interim": tmp_path / "interim",
                    "processed": tmp_path / "processed",
                    "reference": PROJECT_ROOT / base.paths.reference,
                }
            ),
            "collector": base.collector.model_copy(
                update={
                    "db_path": tmp_path / "raw" / "mietcheck.db",
                    "backup_dir": tmp_path / "backup",
                    "portals": ["fake"],
                }
            ),
            "historic": base.historic.model_copy(update={"db_path": tmp_path / "historic.db"}),
        }
    )
    monkeypatch.setattr(cli, "get_settings", lambda: custom)
    monkeypatch.setitem(cli.ADAPTERS, "fake", CliFakeAdapter)
    return custom


def _invoke(*args: str) -> str:
    result = runner.invoke(cli.app, list(args))
    assert result.exit_code == 0, result.output + repr(result.exception)
    return result.output


def test_crawl_status_backup(settings: Settings) -> None:
    _invoke("crawl", "--portal", "fake", "--details", "5")
    stats = json.loads(_invoke("status"))
    assert stats["portals"]["fake"]["listings"] == 3
    assert stats["portals"]["fake"]["details_done"] == 3
    assert "backup ->" in _invoke("backup")
    assert len(list(settings.collector.backup_dir.glob("mietcheck-*.db"))) == 1


def test_unknown_portal_is_rejected(settings: Settings) -> None:
    result = runner.invoke(cli.app, ["crawl", "--portal", "nope"])
    assert result.exit_code != 0


def test_refetch_incomplete(settings: Settings) -> None:
    _invoke("crawl", "--portal", "fake", "--details", "5")
    output = _invoke("refetch-incomplete", "--portal", "fake", "--required-key", "missing")
    assert "3 detail pages queued again" in output


def test_llm_export_writes_requests(settings: Settings) -> None:
    repo = ListingRepository(settings.collector.db_path)
    repo.upsert_seen(
        [ListingStub(portal="kleinanzeigen", listing_id="1", url="u")], has_details=True
    )
    repo.save_detail(
        ListingDetail(portal="kleinanzeigen", listing_id="1", content={"description": DESCRIPTION})
    )
    repo.close()
    output = _invoke("llm", "export")
    assert int(output.split()[0]) > 0
    assert (settings.collector.backup_dir / "llm" / "requests.jsonl").exists()


def test_process_builds_parquet(settings: Settings) -> None:
    snapshots = settings.paths.raw.parent / "snapshots"
    snapshots.mkdir(parents=True)
    repo = ListingRepository(snapshots / "mietcheck-20261020-0000.db")
    repo.upsert_seen(
        [ListingStub(portal="immoscout", listing_id="1", url="u", summary={"title": "2 Zi"})],
        has_details=True,
    )
    repo.save_detail(
        ListingDetail(
            portal="immoscout",
            listing_id="1",
            content={"attributes": {"obj_baseRent": "900", "obj_livingSpace": "60"}},
        )
    )
    repo.close()
    geo = settings.paths.interim / "geo"
    geo.mkdir(parents=True)
    pd.DataFrame(
        [("Teststraße", "001", "10115", "gut", "Ost", 52.53, 13.39, "Mitte")],
        columns=["strasse", "hnr", "plz", "wol", "stadtteil", "lat", "lon", "ortsteil"],
    ).assign(bezname="Mitte", plr_name="P", plr_id="01").to_parquet(geo / "addresses_2026.parquet")
    assert "1 listings" in _invoke("process")
    assert (settings.paths.processed / "listings.parquet").exists()
    assert (settings.paths.processed / "feature_priors.json").exists()


def test_historic_status_and_requeue(settings: Settings) -> None:
    assert "captures" in json.loads(_invoke("historic", "status"))
    assert "captures requeued" in _invoke("historic", "requeue", "--status", "empty")


def test_data_dirs_can_be_overridden(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> None:
    get_settings.cache_clear()
    monkeypatch.setenv("MIETCHECK_DATA_PROCESSED", str(tmp_path))
    try:
        assert get_settings().paths.resolve("processed") == tmp_path
    finally:
        get_settings.cache_clear()
