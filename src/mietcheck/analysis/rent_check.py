"""'Check my rent' for one flat entered by a user: strict interval plus probabilistic estimate.

Used by the Streamlit page and the web API, so both give the same answer.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field

import numpy as np

from mietcheck.domain.legal import legal_rent
from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery, LegalRentResult
from mietcheck.domain.orientierungshilfe import EnergyInput, Orientierungshilfe, energy_checkboxes
from mietcheck.domain.probabilistic import probability_over_cap, simulate_ovm
from mietcheck.geo.addresses import ParsedAddress
from mietcheck.geo.wohnlage_index import GeoMatch, WohnlageIndex

SAMPLES = 2000


@dataclass(frozen=True)
class RentCheckInput:
    """What a user enters about their flat."""

    street: str
    number: str
    plz: str
    area_m2: float
    year_built: int
    rent_cold: float
    energy_kwh: float | None = None
    full_equipment: bool = True
    features: Mapping[str, bool] = field(default_factory=dict)
    others_absent: bool = False  # every feature not ticked is known to be absent


@dataclass(frozen=True)
class RentCheckResult:
    """Location, strict result and probability that the rent is over the cap."""

    geo: GeoMatch
    legal: LegalRentResult
    # definitely_over | definitely_compliant | possibly_over | not_assessable |
    # exempt_new_build | possibly_exempt (built in 2014, the day of first use decides)
    verdict: str
    p_over_cap: float | None
    ovm_p10: float | None
    ovm_p50: float | None
    ovm_p90: float | None

    def excess_min(self, flat: RentCheckInput) -> float | None:
        """Monthly amount over the cap even in the landlord's most favourable case."""
        if self.legal.cap is None or self.legal.exempt_new_build is not False:
            return None
        return max(flat.rent_cold - self.legal.cap.high * flat.area_m2, 0.0)


def check_rent(
    flat: RentCheckInput,
    table: MietspiegelTable,
    hilfe: Orientierungshilfe,
    addresses: WohnlageIndex,
    priors: Mapping[str, float],
) -> RentCheckResult:
    """Strict OVM/cap interval and Monte-Carlo probability for one flat."""
    geo = addresses.resolve(ParsedAddress(street=flat.street, number=flat.number, plz=flat.plz))
    features: dict[str, bool | None] = (
        dict.fromkeys(hilfe.all_feature_ids(), False) if flat.others_absent else {}
    )
    features.update(flat.features)
    query = FlatQuery(
        area_m2=flat.area_m2,
        year_min=flat.year_built,
        year_max=flat.year_built,
        wohnlagen=geo.wohnlagen,
        regions=geo.regions,
        features=features,
        energy_kwh=flat.energy_kwh,
        full_equipment=flat.full_equipment,
    )
    legal = legal_rent(query, table, hilfe)
    if legal.exempt_new_build and not legal.in_scope:
        return RentCheckResult(geo, legal, "exempt_new_build", None, None, None, None)
    if not legal.in_scope or legal.cap is None:
        return RentCheckResult(geo, legal, "not_assessable", None, None, None, None)
    per_m2 = flat.rent_cold / flat.area_m2
    if legal.exempt_new_build:
        verdict = "exempt_new_build"
    elif legal.exempt_new_build is None:
        verdict = "possibly_exempt"
    elif per_m2 > legal.cap.high:
        verdict = "definitely_over"
    elif per_m2 <= legal.cap.low:
        verdict = "definitely_compliant"
    else:
        verdict = "possibly_over"
    flags = energy_checkboxes(hilfe, EnergyInput(kwh=flat.energy_kwh))
    samples = simulate_ovm(query, table, hilfe, priors, n=SAMPLES, energy_flags=flags)
    p10, p50, p90 = (float(q) for q in np.quantile(samples, [0.1, 0.5, 0.9]))
    return RentCheckResult(
        geo, legal, verdict, probability_over_cap(per_m2, samples), p10, p50, p90
    )
