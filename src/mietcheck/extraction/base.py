"""Port for feature extractors."""

from __future__ import annotations

from abc import ABC, abstractmethod

from pydantic import BaseModel, Field


class TextFeatures(BaseModel):
    """Facts found in title + description. ``None`` = not mentioned (unknown)."""

    furnished: bool | None = None
    temporary: bool | None = None
    swap: bool | None = None
    wg_room: bool | None = None
    wbs_required: bool | None = None
    senior_housing: bool | None = None
    year_built: int | None = None
    year_min: int | None = None  # e.g. "Altbau" -> up to 1949
    year_max: int | None = None
    first_occupancy: bool | None = None  # "Erstbezug" (new build or after refurbishment)
    comprehensive_modernisation: bool | None = None  # possible exemption, § 556f BGB
    mietspiegel: dict[str, bool] = Field(default_factory=dict)  # Orientierungshilfe ids


class FeatureExtractor(ABC):
    """Extracts :class:`TextFeatures` from a listing's free text."""

    name: str

    @abstractmethod
    def extract(self, title: str | None, description: str | None) -> TextFeatures:
        """Return the features found in ``title`` and ``description``."""
