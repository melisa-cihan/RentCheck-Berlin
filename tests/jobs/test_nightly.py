from pathlib import Path

import pytest

from mietcheck.collector.models import ListingStub
from mietcheck.jobs.nightly import NightlyPaths, newest_backup
from mietcheck.storage.sqlite_repo import ListingRepository


def _db(path: Path, listings: int) -> None:
    repo = ListingRepository(path)
    repo.upsert_seen(
        [ListingStub(portal="p", listing_id=str(i), url="u") for i in range(listings)],
        has_details=False,
    )
    repo.close()


def test_newest_backup_picks_latest_non_empty(tmp_path: Path) -> None:
    _db(tmp_path / "mietcheck-20261017-1551.db", 3)
    _db(tmp_path / "mietcheck-20261018-0351.db", 5)
    _db(tmp_path / "mietcheck-20261018-0951.db", 0)  # e.g. backup right after a restart
    (tmp_path / "other.db").touch()
    assert newest_backup(tmp_path).name == "mietcheck-20261018-0351.db"


def test_newest_backup_missing(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        newest_backup(tmp_path)


def test_paths_layout(tmp_path: Path) -> None:
    paths = NightlyPaths(backup_root=tmp_path, work=tmp_path / "work", reference=tmp_path)
    assert paths.llm == tmp_path / "llm"
    assert paths.processed == tmp_path / "processed"


def test_missing_boundaries_are_downloaded_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    from mietcheck.jobs import nightly

    calls: list[str] = []

    def fake_download(client: object, name: str, target: Path) -> Path:
        calls.append(name)
        (target / f"{name}.geojson").write_text("{}")
        return target / f"{name}.geojson"

    monkeypatch.setattr(nightly, "download_layer", fake_download)
    (tmp_path / "geo").mkdir()
    (tmp_path / "geo" / "ortsteile.geojson").write_text("{}")
    nightly.ensure_boundaries(None, tmp_path / "geo")  # type: ignore[arg-type]
    nightly.ensure_boundaries(None, tmp_path / "geo")  # type: ignore[arg-type]
    assert calls == ["lor_planungsraeume", "bezirke", "lor_bezirksregionen"]
