"""Probabilistic OVM estimates for all assessed listings (analysis step).

Priors: for every Orientierungshilfe feature, the share of listings with an LLM answer in which
the feature is explicitly present, clipped to [MIN_PRIOR, MAX_PRIOR]. This is a lower bound of
the true prevalence for positive features (listings advertise what they have) and a
conservative floor for negative ones, which listings rarely mention.
"""

from __future__ import annotations

import zlib

import numpy as np
import pandas as pd

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery
from mietcheck.domain.orientierungshilfe import EnergyInput, Orientierungshilfe, energy_checkboxes
from mietcheck.domain.probabilistic import probability_over_cap, simulate_ovm

MIN_PRIOR = 0.01
MAX_PRIOR = 0.95
LIKELY_OVER = 0.9
LIKELY_COMPLIANT = 0.1


def estimate_priors(frame: pd.DataFrame, hilfe: Orientierungshilfe) -> dict[str, float]:
    """Feature priors from listings whose text was read by the LLM."""
    queries = [
        FlatQuery.model_validate_json(q)
        for q in frame.loc[frame["extractor"] == "llm+regex", "query_json"].dropna()
    ]
    n = max(1, len(queries))
    return {
        fid: min(MAX_PRIOR, max(MIN_PRIOR, sum(q.features.get(fid) is True for q in queries) / n))
        for fid in sorted(hilfe.all_feature_ids())
    }


def add_probabilistic(
    frame: pd.DataFrame,
    table: MietspiegelTable,
    hilfe: Orientierungshilfe,
    priors: dict[str, float],
    n: int = 1000,
) -> pd.DataFrame:
    """Add ``ovm_p10``, ``ovm_p50``, ``ovm_p90``, ``p_over_cap`` and ``prob_class``."""
    out = frame.copy()
    columns: dict[str, list[float | str | None]] = {
        "ovm_p10": [],
        "ovm_p50": [],
        "ovm_p90": [],
        "p_over_cap": [],
        "prob_class": [],
    }
    for row in out.to_dict("records"):
        result: dict[str, float | str | None] = dict.fromkeys(columns)
        query_json = row.get("query_json")
        rent, area = row.get("rent_cold"), row.get("area_m2")
        assessable = (
            isinstance(query_json, str)
            and row.get("in_scope") is True
            and row.get("exempt_new_build") is False
            and isinstance(rent, float)
            and pd.notna(rent)
            and isinstance(area, float)
            and area > 0
        )
        if assessable:
            query = FlatQuery.model_validate_json(str(query_json))
            energy = EnergyInput(
                kwh=query.energy_kwh,
                is_demand=query.energy_is_demand,
                includes_hot_water=query.energy_includes_hot_water,
                monument=query.monument,
            )
            samples = simulate_ovm(
                query,
                table,
                hilfe,
                priors,
                n=n,
                seed=zlib.crc32(str(row["listing_id"]).encode()),
                energy_flags=energy_checkboxes(hilfe, energy),
            )
            p_over = probability_over_cap(float(rent) / float(area), samples)  # type: ignore[arg-type]
            if p_over is not None:
                p10, p50, p90 = (float(x) for x in np.quantile(samples, [0.1, 0.5, 0.9]))
                result.update(ovm_p10=p10, ovm_p50=p50, ovm_p90=p90, p_over_cap=p_over)
                result["prob_class"] = (
                    "likely_over"
                    if p_over >= LIKELY_OVER
                    else "likely_compliant"
                    if p_over <= LIKELY_COMPLIANT
                    else "uncertain"
                )
        for key in columns:
            columns[key].append(result[key])
    for key, values in columns.items():
        out[key] = values
    return out
