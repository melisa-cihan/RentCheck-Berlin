"""Port definition every portal adapter implements."""

from __future__ import annotations

from abc import ABC, abstractmethod

from mietcheck.collector.http import PoliteClient
from mietcheck.collector.models import ListingDetail, ListingStub, SearchPage


class PortalAdapter(ABC):
    """Access to one listing portal.

    Adapters translate between the portal's wire format and :mod:`mietcheck.collector.models`.
    They must drop personal data (names, phone numbers, e-mail addresses) before returning.
    """

    name: str
    has_details: bool = True
    stateless_http: bool = False  # see PoliteClient

    def __init__(self, client: PoliteClient) -> None:
        self._client = client

    @abstractmethod
    def search_page(self, page: int) -> SearchPage:
        """Return one page (1-based) of Berlin rental results, newest first."""

    def fetch_detail(self, stub: ListingStub) -> ListingDetail | None:
        """Return the detail content of ``stub``; ``None`` when the portal has no detail step."""
        return None

    @staticmethod
    def detail_is_complete(detail: ListingDetail) -> bool:
        """Whether a parsed detail page contains the structured fields we expect."""
        return bool(detail.content)
