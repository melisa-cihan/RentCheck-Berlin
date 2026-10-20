"""How much did the local comparative rent change from the Mietspiegel 2024 to 2026?

Per flat: the same query (Wohnlage, region, construction years, size) is placed in both tables.
Only flats that fall into exactly one cell in each table are compared, and only those built
before 2023 (the 2024 table ends with "2016 bis 2022"). The cell mean is compared, i.e. the
comparative rent before the Orientierungshilfe moves it within the span.
"""

from __future__ import annotations

from typing import Any

import pandas as pd

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.models import FlatQuery

LAST_YEAR_2024 = 2022


def cell_means(flats: pd.DataFrame, old: MietspiegelTable, new: MietspiegelTable) -> pd.DataFrame:
    """Cell mean in the old and the new table for every flat with an unambiguous cell."""
    rows = []
    for record in flats.to_dict("records"):
        raw = record.get("query_json")
        if not isinstance(raw, str):
            continue
        query = FlatQuery.model_validate_json(raw)
        if query.year_max > LAST_YEAR_2024:
            continue
        before, after = old.candidates(query), new.candidates(query)
        if len(before) == 1 and len(after) == 1:
            rows.append(
                {
                    "listing_id": record["listing_id"],
                    "wohnlage": after[0].wohnlage.value,
                    "period": after[0].period,
                    "old": before[0].mean,
                    "new": after[0].mean,
                }
            )
    out = pd.DataFrame(rows, columns=["listing_id", "wohnlage", "period", "old", "new"])
    out["change"] = out["new"] / out["old"] - 1
    return out


def change_report(
    flats: pd.DataFrame, old: MietspiegelTable, new: MietspiegelTable
) -> dict[str, Any]:
    """Median change of the comparative rent per flat, overall, by Wohnlage and by period."""
    means = cell_means(flats, old, new)

    def summarise(frame: pd.DataFrame) -> dict[str, Any]:
        return {
            "n": len(frame),
            "median_change": float(frame["change"].median()) if len(frame) else None,
            "median_old": float(frame["old"].median()) if len(frame) else None,
            "median_new": float(frame["new"].median()) if len(frame) else None,
        }

    return {
        "editions": [old.edition, new.edition],
        "overall": summarise(means),
        "by_wohnlage": {w: summarise(g) for w, g in means.groupby("wohnlage")},
        "by_period": {p: summarise(g) for p, g in means.groupby("period")},
    }
