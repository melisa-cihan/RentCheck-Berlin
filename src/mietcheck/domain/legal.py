"""Legal maximum rent under the Mietpreisbremse and classification of asking rents.

The Mietpreisbremse (§ 556d BGB) caps the rent of a new lease at 110 % of the local
comparative rent (ortsübliche Vergleichsmiete, OVM). New buildings first used or let after
1 October 2014 are exempt (§ 556f BGB).
"""

from __future__ import annotations

from enum import StrEnum

from pydantic import BaseModel

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery, Interval, LegalRentResult
from mietcheck.domain.orientierungshilfe import EnergyInput, Orientierungshilfe, ovm_interval

NEW_BUILD_EXEMPTION_YEAR = 2014  # first use after 1 Oct 2014; year 2014 itself is ambiguous


class LegalThresholds(BaseModel):
    """Ratios of rent to OVM that define the severity scale."""

    mietpreisbremse: float = 1.10
    mietpreisueberhoehung: float = 1.20
    mietwucher: float = 1.50


class RentClass(StrEnum):
    """Compliance classes with confidence tiers (see docs/methodology.md)."""

    NOT_ASSESSABLE = "not_assessable"
    DEFINITELY_COMPLIANT = "definitely_compliant"
    POSSIBLY_OVER = "possibly_over"
    DEFINITELY_OVER = "definitely_over"


class Classification(BaseModel):
    """Classification of one asking rent."""

    rent_class: RentClass
    ratio: Interval | None = None  # asking rent / OVM (best and worst case)
    excess_eur_month: Interval | None = None  # amount above the cap, >= 0
    severity: str | None = None  # strongest level reached in the landlord-friendly case


def _new_build_exemption(query: FlatQuery) -> bool | None:
    if query.year_min > NEW_BUILD_EXEMPTION_YEAR:
        return True
    if query.year_max < NEW_BUILD_EXEMPTION_YEAR:
        return False
    return None


def legal_rent(
    query: FlatQuery,
    table: MietspiegelTable,
    hilfe: Orientierungshilfe,
    reduced_equipment_deduction: float = 0.33,
    reduced_equipment_max_year: int = 1949,
    cap_factor: float = 1.10,
) -> LegalRentResult:
    """Compute the OVM and Mietpreisbremse cap interval (EUR/m²) for ``query``."""
    reasons = []
    if query.year_min > table.max_year:
        reasons.append(f"built after {table.max_year}: outside the Mietspiegel")
    cells = table.candidates(query)
    if not cells and not reasons:
        reasons.append("no matching Mietspiegel cell")
    if reasons:
        return LegalRentResult(
            in_scope=False,
            reasons_out_of_scope=reasons,
            exempt_new_build=_new_build_exemption(query),
        )

    energy = EnergyInput(
        kwh=query.energy_kwh,
        is_demand=query.energy_is_demand,
        includes_hot_water=query.energy_includes_hot_water,
        monument=query.monument,
    )
    intervals = [ovm_interval(cell, hilfe, query.features, energy) for cell in cells]
    low = min(i.low for i in intervals)
    high = max(i.high for i in intervals)
    notes = []
    could_be_reduced = query.full_equipment is not True and any(
        (c.period_to or 0) <= reduced_equipment_max_year for c in cells
    )
    if could_be_reduced:
        low -= reduced_equipment_deduction
        if query.full_equipment is False:
            high -= reduced_equipment_deduction
        notes.append("reduced-equipment deduction (section 9.4) applied")
    if len({c.row for c in cells}) > 1:
        notes.append(f"{len(cells)} possible Mietspiegel cells")
    ovm = Interval(low=round(low, 4), high=round(high, 4))
    return LegalRentResult(
        in_scope=True,
        cells=cells,
        ovm=ovm,
        cap=ovm.scaled(cap_factor),
        exempt_new_build=_new_build_exemption(query),
        notes=notes,
    )


def classify(
    asking_rent_eur: float,
    area_m2: float,
    result: LegalRentResult,
    thresholds: LegalThresholds | None = None,
) -> Classification:
    """Classify a monthly net cold asking rent against the legal interval.

    ``definitely_over``  asking > cap even in the landlord-friendly case (highest OVM)
    ``definitely_compliant`` asking <= cap even in the tenant-friendly case (lowest OVM)
    ``possibly_over``    in between
    New builds that are (possibly) exempt are not assessable.
    """
    limits = thresholds or LegalThresholds()
    if not result.in_scope or result.ovm is None or result.exempt_new_build is not False:
        return Classification(rent_class=RentClass.NOT_ASSESSABLE)
    per_m2 = asking_rent_eur / area_m2
    ratio = Interval(low=per_m2 / result.ovm.high, high=per_m2 / result.ovm.low)
    cap_low = result.ovm.low * limits.mietpreisbremse * area_m2
    cap_high = result.ovm.high * limits.mietpreisbremse * area_m2
    excess = Interval(
        low=max(asking_rent_eur - cap_high, 0.0), high=max(asking_rent_eur - cap_low, 0.0)
    )
    if ratio.low > limits.mietpreisbremse:
        rent_class = RentClass.DEFINITELY_OVER
    elif ratio.high <= limits.mietpreisbremse:
        rent_class = RentClass.DEFINITELY_COMPLIANT
    else:
        rent_class = RentClass.POSSIBLY_OVER
    severity = None
    for name, limit in (
        ("mietwucher", limits.mietwucher),
        ("mietpreisueberhoehung", limits.mietpreisueberhoehung),
        ("mietpreisbremse", limits.mietpreisbremse),
    ):
        if ratio.low > limit:
            severity = name
            break
    return Classification(
        rent_class=rent_class, ratio=ratio, excess_eur_month=excess, severity=severity
    )
