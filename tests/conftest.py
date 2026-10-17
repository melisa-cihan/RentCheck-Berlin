"""Shared test fixtures."""

from __future__ import annotations

from collections.abc import Callable, Iterator
from pathlib import Path

import httpx
import pytest

from mietcheck.collector.http import PoliteClient
from mietcheck.storage.sqlite_repo import ListingRepository

Handler = Callable[[httpx.Request], httpx.Response]


@pytest.fixture
def repo(tmp_path: Path) -> Iterator[ListingRepository]:
    repository = ListingRepository(tmp_path / "test.db")
    yield repository
    repository.close()


@pytest.fixture
def make_client() -> Callable[[Handler], PoliteClient]:
    """Build a PoliteClient whose requests are answered by ``handler`` without network."""

    def factory(handler: Handler) -> PoliteClient:
        transport = httpx.MockTransport(handler)
        return PoliteClient("test", 5, 0, 0, client=httpx.Client(transport=transport))

    return factory
