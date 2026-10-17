"""Typed domain models."""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel, Field, model_validator


class Wohnlage(StrEnum):
    """Residential location class of the Berlin Mietspiegel."""

    EINFACH = "einfach"
    MITTEL = "mittel"
    GUT = "gut"


class Region(StrEnum):
    """Former East/West Berlin (territory as of 31.12.2000), relevant for 1973-1990 buildings."""

    OST = "Ost"
    WEST = "West"


class MietspiegelCell(BaseModel):
    """One row of the Mietspiegel table (EUR per m² net cold rent per month)."""

    edition: int
    wohnlage: Wohnlage
    row: int
    period: str
    period_from: int | None
    period_to: int | None
    region: Region | None
    area_from: float
    area_to: float | None
    lower: float
    mean: float
    upper: float

    def matches_area(self, area_m2: float) -> bool:
        """``area_from <= area < area_to`` (open upper bound for the last class)."""
        return self.area_from <= area_m2 and (self.area_to is None or area_m2 < self.area_to)


class FlatQuery(BaseModel):
    """What is known about a flat. ``None`` / sets with several values express uncertainty."""

    area_m2: float = Field(gt=0)
    year_min: int
    year_max: int
    wohnlagen: frozenset[Wohnlage] = frozenset(Wohnlage)
    regions: frozenset[Region] = frozenset(Region)
    wendewohnung: bool | None = None
    features: dict[str, bool | None] = Field(default_factory=dict)
    energy_kwh: float | None = None
    energy_is_demand: bool = False
    energy_includes_hot_water: bool = True
    monument: bool = False
    full_equipment: bool | None = True  # Sammelheizung + Bad + IWC

    @model_validator(mode="after")
    def _check_ranges(self) -> FlatQuery:
        if self.year_min > self.year_max:
            raise ValueError("year_min must not exceed year_max")
        if not self.wohnlagen or not self.regions:
            raise ValueError("wohnlagen and regions must not be empty")
        return self


class Interval(BaseModel):
    """Closed interval of EUR/m² values."""

    low: float
    high: float

    def scaled(self, factor: float) -> Interval:
        """Multiply both bounds."""
        return Interval(low=self.low * factor, high=self.high * factor)


class LegalRentResult(BaseModel):
    """Result of the legal-rent computation for one flat."""

    in_scope: bool
    reasons_out_of_scope: list[str] = Field(default_factory=list)
    cells: list[MietspiegelCell] = Field(default_factory=list)
    ovm: Interval | None = None  # ortsübliche Vergleichsmiete per m²
    cap: Interval | None = None  # Mietpreisbremse maximum per m² (OVM * 1.10)
    exempt_new_build: bool | None = None  # True/False/unknown (first use after 1 Oct 2014)
    notes: list[str] = Field(default_factory=list)
