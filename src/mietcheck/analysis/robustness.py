"""How sure are the main results? Uncertainty, assumptions and error checks.

* **Main result** (share of regular flats likely over the limit): bootstrap intervals that resample
  whole buildings or landlords, and the same share under other assumptions and selections.
* **Time on market**: log-rank test, also within the same landlord and within similar flats, and a
  bootstrap interval for the difference between the medians.
* **Duplicates**: merged pairs that contradict each other (other floor) or lack a street.
* **Flats without a construction year**: does the verdict depend on the exact period?
"""

from __future__ import annotations

import zlib
from collections.abc import Mapping
from concurrent.futures import ProcessPoolExecutor
from functools import partial
from typing import Any

import numpy as np
import pandas as pd
from scipy.stats import chi2

from mietcheck.analysis.probabilistic import LIKELY_COMPLIANT, LIKELY_OVER
from mietcheck.analysis.time_on_market import PORTAL, durations, kaplan_meier, median_days
from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery
from mietcheck.domain.orientierungshilfe import EnergyInput, Orientierungshilfe, energy_checkboxes
from mietcheck.domain.probabilistic import probability_over_cap, simulate_ovm
from mietcheck.processing.assess import structured_features
from mietcheck.processing.dedup import PRECISE_GEO

STUDY_END = pd.Timestamp("2026-12-17", tz="UTC")  # later listings were read by keywords only
FIRST_SWEEP = pd.Timedelta(hours=6)
HIDDEN_FLAW = 0.10  # assumed share of each negative feature that listings do not mention
DEFAULT_PRECISION = 0.80  # text features too rare for the evaluation: overall precision
UNKNOWN_FROM, UNKNOWN_TO = 1800, 2026  # year range of a flat without any hint about its age
OLDER_PERIODS = {
    "until 1918": 1900,
    "1919-1949": 1930,
    "1950-1964": 1957,
    "1965-1972": 1968,
    "1973-1985": 1980,
    "1986-1990": 1988,
    "1991-2001": 1996,
    "2002-2009": 2005,
    "2010-2013": 2012,
}


def _value(record: Mapping[str, Any], key: str) -> Any:
    value = record.get(key)
    return None if value is None or value is pd.NA or value != value else value


class _Fields:
    """Attribute access to a table row; missing values read as ``None``."""

    def __init__(self, record: Mapping[str, Any]) -> None:
        self._record = record

    def __getattr__(self, name: str) -> Any:
        return _value(self._record, name)


def _probability(
    record: Mapping[str, Any],
    query: FlatQuery,
    priors: Mapping[str, float],
    engine: tuple[MietspiegelTable, Orientierungshilfe],
    draws: int,
    cap_factor: float = 1.10,
) -> float | None:
    table, hilfe = engine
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
        n=draws,
        seed=zlib.crc32(str(record["listing_id"]).encode()),
        energy_flags=energy_checkboxes(hilfe, energy),
    )
    return probability_over_cap(record["rent_cold"] / record["area_m2"], samples, cap_factor)


# --- main result: sampling ------------------------------------------------------------------


def buildings(flats: pd.DataFrame) -> pd.Series:
    """One key per building; flats without an exact address count as their own building."""
    own = flats["portal"] + ":" + flats["listing_id"].astype(str)
    point = flats["lat"].round(5).astype(str) + "," + flats["lon"].round(5).astype(str)
    return point.where(flats["geo_precision"].isin(PRECISE_GEO), own)


def landlords(flats: pd.DataFrame) -> pd.Series:
    """One key per landlord where the portal tells us, otherwise per building."""
    return flats["landlord_hash"].where(flats["landlord_hash"].notna(), buildings(flats))


def share_interval(
    over: pd.Series, clusters: pd.Series, draws: int = 4000, seed: int = 0
) -> tuple[float, float]:
    """95 % bootstrap interval of a share when whole clusters are resampled."""
    totals = pd.DataFrame({"cluster": clusters.to_numpy(), "over": over.to_numpy(float)})
    grouped = totals.groupby("cluster")["over"].agg(["sum", "size"]).to_numpy(float)
    rng = np.random.default_rng(seed)
    shares = []
    for _ in range(max(1, draws // 500)):
        pick = rng.integers(0, len(grouped), (500, len(grouped)))
        shares.append(grouped[pick, 0].sum(axis=1) / grouped[pick, 1].sum(axis=1))
    low, high = np.quantile(np.concatenate(shares), [0.025, 0.975])
    return float(low), float(high)


# --- main result: assumptions ---------------------------------------------------------------


def prior_scenarios(
    priors: Mapping[str, float], hilfe: Orientierungshilfe
) -> dict[str, dict[str, float]]:
    """Other assumptions about features that a listing does not mention."""
    flaws = {f.id for g in hilfe.groups.values() for f in g.minus}
    return {
        "published": dict(priors),
        "unmentioned features twice as common": {k: min(0.95, 2 * v) for k, v in priors.items()},
        "unmentioned features half as common": {k: v / 2 for k, v in priors.items()},
        "every hidden flaw in 10 % of flats": {
            k: max(v, HIDDEN_FLAW) if k in flaws else v for k, v in priors.items()
        },
        "unmentioned features do not exist": dict.fromkeys(priors, 0.0),
    }


def _scenario(
    records: list[dict[str, Any]],
    name: str,
    priors: Mapping[str, float],
    engine: tuple[MietspiegelTable, Orientierungshilfe],
    precision: Mapping[str, float],
    draws: int,
) -> list[float | None]:
    out = []
    for record in records:
        query, used, cap = FlatQuery.model_validate_json(record["query_json"]), dict(priors), 1.10
        portal = structured_features(_Fields(record))  # type: ignore[arg-type]
        if name == "portal fields only (no text reading)":
            query = query.model_copy(update={"features": portal})
        elif name == "text reading as wrong as measured":
            features = dict(query.features)
            for key, value in query.features.items():
                if value is True and key not in portal:
                    used[key], features[key] = precision.get(key, DEFAULT_PRECISION), None
            query = query.model_copy(update={"features": features})
        elif name == "more than 20 % above the comparative rent":
            cap = 1.20
        out.append(_probability(record, query, used, engine, draws, cap))
    return out


def rerun(
    flats: pd.DataFrame,
    priors: Mapping[str, float],
    engine: tuple[MietspiegelTable, Orientierungshilfe],
    precision: Mapping[str, float],
    draws: int = 1000,
    workers: int = 4,
) -> pd.DataFrame:
    """P(over the limit) of every flat under each assumption (one column per assumption)."""
    scenarios = prior_scenarios(priors, engine[1])
    for name in (
        "portal fields only (no text reading)",
        "text reading as wrong as measured",
        "more than 20 % above the comparative rent",
    ):
        scenarios[name] = dict(priors)
    records = [{str(k): v for k, v in r.items()} for r in flats.to_dict("records")]
    parts = [records[i::workers] for i in range(workers)]
    columns = {}
    with ProcessPoolExecutor(workers) as pool:
        jobs = {
            name: [
                pool.submit(_scenario, part, name, used, engine, precision, draws) for part in parts
            ]
            for name, used in scenarios.items()
        }
        for name, futures in jobs.items():
            values = np.full(len(records), np.nan)
            for i, future in enumerate(futures):
                values[i::workers] = np.array(future.result(), dtype=float)
            columns[name] = values
    return pd.DataFrame(columns, index=flats.index)


def selections(listings: pd.DataFrame, flats: pd.DataFrame) -> dict[str, pd.DataFrame]:
    """The main result for other selections of flats."""
    stock = flats["first_seen"] < listings["first_seen"].min() + FIRST_SWEEP
    modernised = flats["comprehensive_modernisation"].map(lambda v: v is True)
    refurbished = flats["condition"] == "first_time_use_after_refurbishment"
    study = listings[listings["first_seen"] < STUDY_END]
    everything = listings[(listings["category"] == "regular") & listings["prob_class"].notna()]
    return {
        "without flats described as comprehensively modernised": flats[~modernised],
        "also without first occupancy after refurbishment": flats[~modernised & ~refurbished],
        "exact address only": flats[flats["geo_precision"].isin(PRECISE_GEO)],
        "without state-owned landlords": flats[flats["landlord_type"] != "public"],
        "newly advertised flats only": flats[~stock],
        "flats online on the first day": flats[stock],
        "duplicates not removed": everything[everything.index.isin(study.index)],
        "all listings until 23 December": everything[everything["is_canonical"]],
    }


# --- time on market -------------------------------------------------------------------------


def logrank(data: pd.DataFrame, strata: pd.Series | None = None) -> dict[str, float]:
    """(Stratified) log-rank test of flats likely over the limit against compliant ones.

    ``hazard_ratio`` < 1: flats over the limit go offline more slowly (one-step estimate).
    """
    time = data["days"].to_numpy(float)
    event = data["offline"].to_numpy(bool)
    over = (data["prob_class"] == "likely_over").to_numpy()
    codes = np.zeros(len(data), int) if strata is None else pd.factorize(strata)[0]
    difference = variance = 0.0
    used = 0
    for code in np.unique(codes):
        inside = codes == code
        t, e, o = time[inside], event[inside], over[inside]
        if o.all() or not o.any() or not e.any():
            continue
        used += len(t)
        moments = np.unique(t[e])[:, None]
        at_risk, now = t[None] >= moments, (t[None] == moments) & e
        n, n_over = at_risk.sum(axis=1), (at_risk & o).sum(axis=1)
        gone, share = now.sum(axis=1), n_over / n
        difference += float(((now & o).sum(axis=1) - gone * share).sum())
        spread = gone * share * (1 - share) * (n - gone) / np.maximum(n - 1, 1)
        variance += float(spread[n > 1].sum())
    if variance == 0:
        return {"n": used, "p": float("nan"), "hazard_ratio": float("nan")}
    return {
        "n": used,
        "p": float(chi2.sf(difference**2 / variance, 1)),
        "hazard_ratio": float(np.exp(difference / variance)),
    }


def _weighted_median(days: np.ndarray, offline: np.ndarray, weight: np.ndarray) -> float:
    """Kaplan-Meier median with a weight per flat (``days`` sorted in ascending order)."""
    at_risk = np.cumsum(weight[::-1])[::-1]
    unique, start = np.unique(days, return_index=True)
    gone = np.add.reduceat(weight * offline, start)
    survival = np.cumprod(1 - gone / np.maximum(at_risk[start], 1e-9))
    below = np.flatnonzero(survival <= 0.5)
    return float(unique[below[0]]) if len(below) else float("nan")


def median_difference_interval(
    data: pd.DataFrame, clusters: pd.Series, draws: int = 2000, seed: int = 0
) -> tuple[float, float]:
    """95 % bootstrap interval of the difference between the median days online."""
    data = data.assign(cluster=pd.factorize(clusters)[0]).sort_values("days")
    groups = [
        (g["days"].to_numpy(float), g["offline"].to_numpy(float), g["cluster"].to_numpy())
        for g in (data[data["prob_class"] == c] for c in ("likely_over", "likely_compliant"))
    ]
    n, rng, differences = int(data["cluster"].max()) + 1, np.random.default_rng(seed), []
    for _ in range(draws):
        weight = np.bincount(rng.integers(0, n, n), minlength=n).astype(float)
        over, compliant = (_weighted_median(d, o, weight[c]) for d, o, c in groups)
        differences.append(over - compliant)
    low, high = np.nanquantile(differences, [0.025, 0.975])
    return float(low), float(high)


def time_on_market_test(listings: pd.DataFrame) -> dict[str, Any]:
    """Is the difference in days online larger than chance, also between similar flats?"""
    portal = listings[(listings["portal"] == PORTAL) & listings["is_canonical"]]
    data = durations(portal[portal["category"] != "excluded"])
    data = data[
        (data["category"] == "regular")
        & data["prob_class"].isin(["likely_over", "likely_compliant"])
    ]
    size = pd.cut(data["area_m2"], [0, 40, 60, 80, 100, np.inf]).astype(str)
    private = data["landlord_type"] == "private"

    def medians(frame: pd.DataFrame) -> dict[str, float | None]:
        return {
            str(c): median_days(kaplan_meier(g["days"], g["offline"]))
            for c, g in frame.groupby("prob_class")
        }

    return {
        "n": data["prob_class"].value_counts().to_dict(),
        "median_days": medians(data),
        "difference_interval": median_difference_interval(data, landlords(data)),
        "all flats": logrank(data),
        "same landlord": logrank(data, landlords(data)),
        "same district and size": logrank(data, data["bezirk"].astype(str) + size),
        "private landlords": {**logrank(data[private]), "median_days": medians(data[private])},
    }


# --- error checks ---------------------------------------------------------------------------


def duplicate_conflicts(listings: pd.DataFrame) -> dict[str, int]:
    """Merged pairs, and how many of them contradict each other or lack a street."""
    groups = listings[(listings["dup_size"] > 1) & (listings["category"] != "excluded")]
    pairs = groups.merge(groups, on="dup_cluster", suffixes=("_a", "_b"))
    pairs = pairs[
        pairs["portal_a"] + pairs["listing_id_a"].astype(str)
        < pairs["portal_b"] + pairs["listing_id_b"].astype(str)
    ]
    floors = pairs["floor_a"].notna() & pairs["floor_b"].notna()
    return {
        "merged_pairs": len(pairs),
        "both_floors_known": int(floors.sum()),
        "different_floor": int((floors & (pairs["floor_a"] != pairs["floor_b"])).sum()),
        "street_missing": int((pairs["street_a"].isna() | pairs["street_b"].isna()).sum()),
    }


def _periods(
    records: list[dict[str, Any]],
    priors: Mapping[str, float],
    engine: tuple[MietspiegelTable, Orientierungshilfe],
    draws: int,
) -> list[list[float]]:
    out = []
    for record in records:
        query = FlatQuery.model_validate_json(record["query_json"])
        row = []
        for year in OLDER_PERIODS.values():
            known = query.model_copy(update={"year_min": year, "year_max": year})
            p = _probability(record, known, priors, engine, draws)
            row.append(float("nan") if p is None else p)
        out.append(row)
    return out


def without_year(listings: pd.DataFrame) -> pd.DataFrame:
    """Regular flats whose listing gives no hint about the construction year."""
    flats = listings[
        listings["is_canonical"]
        & (listings["category"] == "regular")
        & listings["query_json"].notna()
    ]
    queries = flats["query_json"].map(FlatQuery.model_validate_json)
    unknown = queries.map(lambda q: q.year_min == UNKNOWN_FROM and q.year_max >= UNKNOWN_TO)
    return flats[unknown.astype(bool)]


def year_outcomes(probabilities: pd.DataFrame) -> dict[str, float]:
    """Share of flats whose verdict is the same whatever the older construction period."""
    over = (probabilities >= LIKELY_OVER).all(axis=1)
    compliant = (probabilities <= LIKELY_COMPLIANT).all(axis=1)
    flips = (probabilities >= LIKELY_OVER).any(axis=1) & (probabilities <= LIKELY_COMPLIANT).any(
        axis=1
    )
    return {
        "always over": float(over.mean()),
        "always compliant": float(compliant.mean()),
        "verdict flips": float(flips.mean()),
        "partly unclear": float((~over & ~compliant & ~flips).mean()),
    }


def year_report(
    listings: pd.DataFrame,
    priors: Mapping[str, float],
    engine: tuple[MietspiegelTable, Orientierungshilfe],
    draws: int = 400,
    workers: int = 4,
) -> dict[str, Any]:
    """Verdicts of flats without a construction year for every period under the rent limit."""
    flats = without_year(listings)
    records = [{str(k): v for k, v in r.items()} for r in flats.to_dict("records")]
    run = partial(_periods, priors=priors, engine=engine, draws=draws)
    values = np.full((len(records), len(OLDER_PERIODS)), np.nan)
    with ProcessPoolExecutor(workers) as pool:
        for i, part in enumerate(pool.map(run, [records[i::workers] for i in range(workers)])):
            values[i::workers] = np.array(part, dtype=float).reshape(-1, len(OLDER_PERIODS))
    p = pd.DataFrame(values, columns=list(OLDER_PERIODS), index=flats.index)
    return {
        "n": len(flats),
        "until 2013": year_outcomes(p),
        "until 2009": year_outcomes(p.drop(columns="2010-2013")),
    }


# --- report ---------------------------------------------------------------------------------


def _shares(p: pd.Series) -> dict[str, float]:
    return {
        "n": len(p),
        "over": float((p >= LIKELY_OVER).mean()),
        "compliant": float((p <= LIKELY_COMPLIANT).mean()),
    }


def robustness_report(
    listings: pd.DataFrame,
    priors: Mapping[str, float],
    engine: tuple[MietspiegelTable, Orientierungshilfe],
    precision: Mapping[str, float],
) -> dict[str, Any]:
    """All checks (JSON-ready). Main result = regular flats first seen before ``STUDY_END``."""
    study = listings[(listings["first_seen"] < STUDY_END) & listings["is_canonical"]]
    flats = study[(study["category"] == "regular") & study["prob_class"].notna()]
    over = flats["prob_class"] == "likely_over"
    assumptions = rerun(flats, priors, engine, precision)
    return {
        "main": {
            **_shares(flats["p_over_cap"]),
            "strict": float((flats["rent_class"] == "definitely_over").mean()),
        },
        "intervals": {
            "buildings": share_interval(over, buildings(flats)),
            "landlords": share_interval(over, landlords(flats)),
        },
        "thresholds": {
            str(t): float((flats["p_over_cap"] >= t).mean()) for t in (0.5, 0.8, 0.9, 0.95)
        },
        "assumptions": {str(name): _shares(assumptions[name]) for name in assumptions},
        "selections": {
            name: _shares(frame["p_over_cap"])
            for name, frame in selections(listings, flats).items()
        },
        "time_on_market": time_on_market_test(listings),
        "duplicates": duplicate_conflicts(listings),
        "without_year": year_report(listings, priors, engine),
    }
