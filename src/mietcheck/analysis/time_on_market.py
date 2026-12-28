"""Do overpriced flats stay online longer? Time on market with a Kaplan-Meier estimate.

A listing's time on market runs from its first to its last sighting. The full sweep refreshes
``last_seen`` of every active listing every few hours, so a listing not seen for
``OFFLINE_AFTER`` is taken off the market (event); listings still online are right-censored.
Listings already online when collection started are left out: their start is unknown.

Only ImmoScout24 is used, because its sweeps cover the whole stock. Kleinanzeigen shows just its
newest result pages, so listings drop out of sight there after four to five days while they are
still online. inBerlinWohnen lists only state-owned flats, which are mostly compliant; mixing it in
would compare landlords instead of prices.
"""

from __future__ import annotations

from typing import Any

import numpy as np
import pandas as pd

from mietcheck.analysis.views import CATEGORY_LABEL, STATUS_LABEL

PORTAL = "immoscout"
OFFLINE_AFTER = pd.Timedelta(hours=12)  # two full sweeps (every 6 h) without a sighting
INITIAL_STOCK = pd.Timedelta(hours=6)  # first full sweep after the start = existing stock
MIN_EVENTS = 30  # fewer flats off the market: no median reported
CURVE_DAYS = 60


def durations(flats: pd.DataFrame) -> pd.DataFrame:
    """Days on market and offline flag for flats first seen after the initial stock."""
    first = pd.to_datetime(flats["first_seen"], utc=True)
    last = pd.to_datetime(flats["last_seen"], utc=True)
    snapshot = last.max()
    new = first >= first.min() + INITIAL_STOCK
    out = flats.loc[new].copy()
    out["days"] = (last[new] - first[new]).dt.total_seconds() / 86400
    out["offline"] = last[new] < snapshot - OFFLINE_AFTER
    return out


def kaplan_meier(days: pd.Series, offline: pd.Series) -> pd.DataFrame:
    """Survival curve: share of listings still online after ``day`` days."""
    times = days.to_numpy(float)
    events = offline.to_numpy(bool)
    survival, rows = 1.0, [{"day": 0.0, "survival": 1.0}]
    for day in np.unique(times[events]):
        at_risk = int((times >= day).sum())
        survival *= 1 - int((events & (times == day)).sum()) / at_risk
        rows.append({"day": float(day), "survival": survival})
    return pd.DataFrame(rows)


def median_days(curve: pd.DataFrame) -> float | None:
    """First day on which the survival curve drops to 50 % (None if it never does)."""
    below = curve[curve["survival"] <= 0.5]
    return float(below["day"].iloc[0]) if len(below) else None


def _group(frame: pd.DataFrame, key: str, label: str) -> dict[str, Any]:
    curve = kaplan_meier(frame["days"], frame["offline"])
    events = int(frame["offline"].sum())
    grid = np.arange(0, CURVE_DAYS + 1)
    steps = np.searchsorted(curve["day"].to_numpy(), grid, side="right") - 1
    return {
        "key": key,
        "label": label,
        "n": len(frame),
        "offline": events,
        "median_days": median_days(curve) if events >= MIN_EVENTS else None,
        "curve": [
            {"day": int(d), "survival": float(curve["survival"].iloc[i])}
            for d, i in zip(grid, steps, strict=True)
            if d <= frame["days"].max()
        ],
    }


def time_on_market_report(listings: pd.DataFrame) -> dict[str, Any]:
    """Survival per probabilistic class (regular flats) and per category (JSON-ready)."""
    flats = listings[
        (listings["portal"] == PORTAL)
        & listings["is_canonical"]
        & (listings["category"] != "excluded")
    ]
    data = durations(flats)
    regular = data[(data["category"] == "regular") & data["prob_class"].notna()]
    return {
        "snapshot": str(pd.to_datetime(listings["last_seen"], utc=True).max()),
        "offline_after_hours": OFFLINE_AFTER.total_seconds() / 3600,
        "min_events": MIN_EVENTS,
        "n": len(data),
        "offline": int(data["offline"].sum()),
        "by_class": [
            _group(regular[regular["prob_class"] == c], c, STATUS_LABEL[c])
            for c in STATUS_LABEL
            if (regular["prob_class"] == c).any()
        ],
        "by_category": [
            _group(data[data["category"] == c], c, CATEGORY_LABEL[c])
            for c in CATEGORY_LABEL
            if (data["category"] == c).any()
        ],
    }
