from pathlib import Path

import pytest

from mietcheck.jobs.nightly import NightlyPaths, newest_backup


def test_newest_backup_picks_latest_timestamp(tmp_path: Path) -> None:
    for name in ("mietcheck-20261017-1551.db", "mietcheck-20261018-0351.db", "other.db"):
        (tmp_path / name).touch()
    assert newest_backup(tmp_path).name == "mietcheck-20261018-0351.db"


def test_newest_backup_missing(tmp_path: Path) -> None:
    with pytest.raises(FileNotFoundError):
        newest_backup(tmp_path)


def test_paths_layout(tmp_path: Path) -> None:
    paths = NightlyPaths(backup_root=tmp_path, work=tmp_path / "work", reference=tmp_path)
    assert paths.llm == tmp_path / "llm"
    assert paths.processed == tmp_path / "processed"
