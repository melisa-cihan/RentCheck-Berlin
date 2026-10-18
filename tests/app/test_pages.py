"""Smoke test: every app page renders on the local processed data (skipped without data)."""

import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "data" / "processed" / "listings.parquet"
PAGES = ["Home.py", *sorted(p.name for p in (ROOT / "app" / "pages").glob("*.py"))]

pytestmark = pytest.mark.skipif(not DATA.exists(), reason="needs data/processed/listings.parquet")


@pytest.mark.parametrize("page", PAGES)
def test_page_renders(page: str) -> None:
    from streamlit.testing.v1 import AppTest

    sys.path.insert(0, str(ROOT / "app"))
    path = ROOT / "app" / (page if page == "Home.py" else f"pages/{page}")
    at = AppTest.from_file(str(path), default_timeout=120).run()
    assert not at.exception
