"""Spanneneinordnung (placement within the rent span) after the Orientierungshilfe.

Each of five feature groups contributes +1, 0 or -1 by simple majority of positive vs.
negative features. Each +1 adds ``group_weight`` of (upper - mean), each -1 subtracts
``group_weight`` of (mean - lower). Unknown features yield a range of possible group results.
"""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from mietcheck.domain.models import Interval, MietspiegelCell

Direction = Literal["plus", "minus"]


class Feature(BaseModel):
    """One checkbox of the Orientierungshilfe."""

    id: str
    text: str
    max_year: int | None = None
    min_year: int | None = None
    exclude_periods: list[str] = []
    kind: Literal["standard", "energy"] = "standard"
    threshold: float | None = None
    direction: Literal["above", "below"] | None = None
    exclusive_with: str | None = None
    note: str | None = None

    def applies_to(self, cell: MietspiegelCell, enforce_periods: bool = True) -> bool:
        """Whether the feature counts for the construction period of ``cell``.

        ``enforce_periods=False`` mimics the official online query, which (as of 10/2026)
        ignores the period restrictions printed in the brochure.
        """
        if not enforce_periods:
            return True
        if self.max_year is not None and (cell.period_to is None or cell.period_to > self.max_year):
            return False
        if self.min_year is not None and (
            cell.period_from is None or cell.period_from < self.min_year
        ):
            return False
        return cell.period not in self.exclude_periods


class FeatureGroup(BaseModel):
    """A Merkmalgruppe with its negative and positive features."""

    name: str
    minus: list[Feature]
    plus: list[Feature]


class EnergyRules(BaseModel):
    """Adjustments before comparing an energy value with the thresholds."""

    demand_certificate_factor: float
    decentral_hot_water_surcharge: float
    monument_ignores_minus: bool


class Orientierungshilfe(BaseModel):
    """The full Orientierungshilfe of one Mietspiegel edition."""

    edition: int
    group_weight: float
    groups: dict[str, FeatureGroup]
    energy: EnergyRules
    enforce_periods: bool = True  # brochure rule; False = behave like the online query

    def all_feature_ids(self) -> set[str]:
        """Ids of every feature in every group."""
        return {f.id for g in self.groups.values() for f in (*g.minus, *g.plus)}


class EnergyInput(BaseModel):
    """Energy certificate information of a flat."""

    kwh: float | None = None
    is_demand: bool = False
    includes_hot_water: bool = True
    monument: bool = False


def _energy_flags(
    group: FeatureGroup, rules: EnergyRules, energy: EnergyInput
) -> dict[str, bool | None]:
    """Derive the energy checkboxes from a kWh value (unknown when no value is given)."""
    flags: dict[str, bool | None] = {}
    value = energy.kwh
    if value is not None and not energy.includes_hot_water:
        value += rules.decentral_hot_water_surcharge
    factor = rules.demand_certificate_factor if energy.is_demand else 1.0
    for feature in (*group.minus, *group.plus):
        if feature.kind != "energy" or feature.threshold is None:
            continue
        if value is None:
            continue  # no value: keep whatever the caller knows about the checkbox
        threshold = feature.threshold * factor
        hit = value > threshold if feature.direction == "above" else value < threshold
        if feature.direction == "above" and energy.monument and rules.monument_ignores_minus:
            hit = False
        flags[feature.id] = hit
    return flags


def energy_checkboxes(hilfe: Orientierungshilfe, energy: EnergyInput) -> dict[str, bool]:
    """Energy checkboxes implied by a kWh value (empty when no value is known)."""
    flags: dict[str, bool] = {}
    for group in hilfe.groups.values():
        flags.update(
            {k: v for k, v in _energy_flags(group, hilfe.energy, energy).items() if v is not None}
        )
    return flags


def _count(
    features: list[Feature],
    values: dict[str, bool | None],
    cell: MietspiegelCell,
    enforce_periods: bool = True,
) -> tuple[int, int]:
    """Return (known true, additionally possible) counts of the applicable features.

    The insulation/heating item and the energy items of the same direction are alternatives
    (section 10.4 A): the block counts as many checkboxes as the better of the two options.
    """
    applicable = [f for f in features if f.applies_to(cell, enforce_periods)]
    regular = [f for f in applicable if f.kind != "energy" and not f.exclusive_with]
    alternatives = [f for f in applicable if f.kind == "energy" or f.exclusive_with]

    true = sum(1 for f in regular if values.get(f.id) is True)
    possible = sum(1 for f in regular if values.get(f.id) is None)

    insulation = [f for f in alternatives if f.kind != "energy"]
    energy = [f for f in alternatives if f.kind == "energy"]
    options = [insulation, energy]
    known = [sum(1 for f in opt if values.get(f.id) is True) for opt in options]
    reachable = [sum(1 for f in opt if values.get(f.id) is not False) for opt in options]
    true += max(known)
    possible += max(reachable) - max(known)
    return true, possible


def _sign(value: int) -> int:
    return (value > 0) - (value < 0)


def group_score_range(
    group: FeatureGroup,
    values: dict[str, bool | None],
    cell: MietspiegelCell,
    enforce_periods: bool = True,
) -> tuple[int, int]:
    """Smallest and largest possible group result (-1, 0 or +1) given unknown features."""
    plus_true, plus_possible = _count(group.plus, values, cell, enforce_periods)
    minus_true, minus_possible = _count(group.minus, values, cell, enforce_periods)
    lowest = _sign(plus_true - (minus_true + minus_possible))
    highest = _sign((plus_true + plus_possible) - minus_true)
    return lowest, highest


def place_in_span(cell: MietspiegelCell, net_groups: float, weight: float) -> float:
    """OVM for a net group balance (e.g. +1 = one group more positive than negative)."""
    if net_groups >= 0:
        return cell.mean + net_groups * weight * (cell.upper - cell.mean)
    return cell.mean + net_groups * weight * (cell.mean - cell.lower)


def ovm_interval(
    cell: MietspiegelCell,
    hilfe: Orientierungshilfe,
    features: dict[str, bool | None],
    energy: EnergyInput,
) -> Interval:
    """Interval of the local comparative rent (EUR/m²) for ``cell`` under unknown features."""
    low_sum = high_sum = 0
    for group in hilfe.groups.values():
        values = {**features, **_energy_flags(group, hilfe.energy, energy)}
        low, high = group_score_range(group, values, cell, hilfe.enforce_periods)
        low_sum += low
        high_sum += high
    return Interval(
        low=place_in_span(cell, low_sum, hilfe.group_weight),
        high=place_in_span(cell, high_sum, hilfe.group_weight),
    )
