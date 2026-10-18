"""Probabilistic OVM estimate: Monte Carlo over unknown features and candidate cells.

The strict interval (:func:`mietcheck.domain.legal.legal_rent`) assumes every unknown feature
could take its worst or best value. Here every unknown feature is drawn with a prior
probability instead (estimated from listings that state it), and an unclear Mietspiegel cell
is drawn uniformly from the candidate cells. The result is a distribution of the local
comparative rent per m², from which the probability that an asking rent exceeds the
Mietpreisbremse cap follows.
"""

from __future__ import annotations

from collections.abc import Mapping

import numpy as np

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery, MietspiegelCell
from mietcheck.domain.orientierungshilfe import Feature, FeatureGroup, Orientierungshilfe

DEFAULT_PRIOR = 0.01
REDUCED_EQUIPMENT_PRIOR = 0.02  # share of flats without central heating/bath (assumption)


def _group_counts(
    features: list[Feature],
    known: Mapping[str, bool],
    priors: Mapping[str, float],
    cell: MietspiegelCell,
    enforce_periods: bool,
    rng: np.random.Generator,
    n: int,
) -> np.ndarray:
    """Simulated number of ticked boxes for one side (plus or minus) of a group, shape (n,)."""
    applicable = [f for f in features if f.applies_to(cell, enforce_periods)]
    regular = [f for f in applicable if f.kind != "energy" and not f.exclusive_with]
    energy = [f for f in applicable if f.kind == "energy"]
    insulation = [f for f in applicable if f.exclusive_with]
    counts = np.zeros(n, dtype=int)
    for feature in regular:
        if feature.id in known:
            counts += int(known[feature.id])
        else:
            counts += rng.random(n) < priors.get(feature.id, DEFAULT_PRIOR)
    # Insulation item and energy items are alternatives: the block counts the larger option.
    energy_known = [f for f in energy if f.id in known]
    energy_count = (
        np.full(n, sum(int(known[f.id]) for f in energy_known))
        if energy_known
        else np.zeros(n, dtype=int)
    )
    insulation_count = np.zeros(n, dtype=int)
    for feature in insulation:
        if feature.id in known:
            insulation_count += int(known[feature.id])
        else:
            insulation_count += rng.random(n) < priors.get(feature.id, DEFAULT_PRIOR)
    return np.asarray(counts + np.maximum(energy_count, insulation_count))


def _group_scores(
    group: FeatureGroup,
    known: Mapping[str, bool],
    priors: Mapping[str, float],
    cell: MietspiegelCell,
    enforce_periods: bool,
    rng: np.random.Generator,
    n: int,
) -> np.ndarray:
    plus = _group_counts(group.plus, known, priors, cell, enforce_periods, rng, n)
    minus = _group_counts(group.minus, known, priors, cell, enforce_periods, rng, n)
    return np.asarray(np.sign(plus - minus))


def simulate_ovm(
    query: FlatQuery,
    table: MietspiegelTable,
    hilfe: Orientierungshilfe,
    priors: Mapping[str, float],
    n: int = 1000,
    seed: int = 0,
    energy_flags: Mapping[str, bool] | None = None,
) -> np.ndarray:
    """``n`` samples of the OVM per m² (empty array when no cell matches).

    ``energy_flags`` are the energy checkboxes derived from a kWh value (if known).
    """
    cells = table.candidates(query)
    if not cells:
        return np.array([])
    rng = np.random.default_rng(seed)
    known = {k: v for k, v in query.features.items() if v is not None}
    known.update(energy_flags or {})
    choice = rng.integers(0, len(cells), size=n)
    samples = np.empty(n)
    for index, cell in enumerate(cells):
        mask = choice == index
        size = int(mask.sum())
        if not size:
            continue
        net = sum(
            _group_scores(group, known, priors, cell, hilfe.enforce_periods, rng, size)
            for group in hilfe.groups.values()
        )
        weight = hilfe.group_weight
        up = cell.mean + net * weight * (cell.upper - cell.mean)
        down = cell.mean + net * weight * (cell.mean - cell.lower)
        samples[mask] = np.where(net >= 0, up, down)
        if query.full_equipment is not True and (cell.period_to or 0) <= 1949:
            reduced = (
                np.ones(size, dtype=bool)
                if query.full_equipment is False
                else rng.random(size) < REDUCED_EQUIPMENT_PRIOR
            )
            samples[mask] -= np.where(reduced, 0.33, 0.0)
    return samples


def probability_over_cap(
    asking_per_m2: float, samples: np.ndarray, cap_factor: float = 1.10
) -> float | None:
    """Share of simulated OVMs for which the asking rent exceeds the Mietpreisbremse cap."""
    if samples.size == 0:
        return None
    return float(np.mean(asking_per_m2 > samples * cap_factor))
