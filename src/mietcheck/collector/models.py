"""Data passed between portal adapters, collection services and storage."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class ListingStub(BaseModel):
    """A listing as seen on a search result page.

    ``summary`` holds the portal's search-level fields (price, area, rooms, address ...)
    with personal data already removed.
    """

    portal: str
    listing_id: str
    url: str
    summary: dict[str, Any] = Field(default_factory=dict)


class ListingDetail(BaseModel):
    """Detail-page content of one listing, personal data removed."""

    portal: str
    listing_id: str
    content: dict[str, Any]


class SearchPage(BaseModel):
    """One page of search results."""

    stubs: list[ListingStub]
    total_pages: int | None = None
    total_results: int | None = None
