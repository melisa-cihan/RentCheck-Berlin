"""Duplicate detection across portals and reposts within a portal.

Two listings are the same flat when they are on different portals (or, on the same portal, were
not online at the same time: a repost), are in the same PLZ (and on the same street / within
``MAX_DISTANCE_M`` when both are known), have the same number of rooms, the same floor (when both
are known), a living area within ``AREA_TOLERANCE_M2`` and a price within ``PRICE_TOLERANCE``. If
a listing gives no street, the titles have to be similar as well. Matching pairs are merged into
clusters by complete linkage (a listing joins a cluster only if it matches every member, so a
vague record cannot chain two different flats together); one canonical record per cluster (the
most complete one) is used for statistics.
"""

from __future__ import annotations

import math
import re

import pandas as pd

from mietcheck.geo.addresses import normalize_street

AREA_TOLERANCE_M2 = 1.0
PRICE_TOLERANCE = 0.03
MAX_DISTANCE_M = 200.0
MIN_TITLE_OVERLAP = 0.6  # shared words, needed when a street is missing
PLACE_ONLY = re.compile(r"berlin\s*(-|,|$)", re.IGNORECASE)  # "Berlin - Neukölln" is no street
PRECISE_GEO = {"address", "coordinates"}
EARTH_RADIUS_M = 6_371_000.0


def _close(a: float | None, b: float | None, tolerance: float) -> bool | None:
    """Relative closeness; ``None`` when one value is missing."""
    if a is None or b is None or pd.isna(a) or pd.isna(b):
        return None
    return abs(a - b) <= tolerance * max(a, b)


def _distance_m(a: pd.Series, b: pd.Series) -> float:
    lat1, lon1, lat2, lon2 = map(math.radians, (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = (
        math.sin((lat2 - lat1) / 2) ** 2
        + math.cos(lat1) * math.cos(lat2) * math.sin((lon2 - lon1) / 2) ** 2
    )
    return 2 * EARTH_RADIUS_M * math.asin(math.sqrt(h))


def _similar_titles(a: object, b: object) -> bool:
    words_a, words_b = (set(re.findall(r"\w+", str(t or "").lower())) for t in (a, b))
    shared, total = len(words_a & words_b), len(words_a | words_b)
    return total > 0 and shared / total >= MIN_TITLE_OVERLAP


def _online_together(a: pd.Series, b: pd.Series) -> bool:
    return bool(a["first_seen"] <= b["last_seen"] and b["first_seen"] <= a["last_seen"])


def is_same_flat(a: pd.Series, b: pd.Series) -> bool:
    """Pairwise rule (``a`` and ``b`` are already in the same PLZ/area block).

    Two listings on the same portal that are online at the same time are different flats
    (e.g. identical units of a new development); a repost replaces the earlier listing.
    """
    if a["portal"] == b["portal"] and _online_together(a, b):
        return False
    if pd.notna(a["area_m2"]) and pd.notna(b["area_m2"]):
        if abs(a["area_m2"] - b["area_m2"]) > AREA_TOLERANCE_M2:
            return False
    else:
        return False
    for field in ("rooms", "floor"):
        if pd.notna(a.get(field)) and pd.notna(b.get(field)) and a[field] != b[field]:
            return False
    price = _close(a["rent_cold"], b["rent_cold"], PRICE_TOLERANCE)
    if price is None:
        price = _close(a["rent_total"], b["rent_total"], PRICE_TOLERANCE)
    if not price:
        return False
    if a["street_key"] and b["street_key"]:
        if a["street_key"] != b["street_key"]:
            return False
    elif not _similar_titles(a.get("title"), b.get("title")):
        return False
    both_precise = a["geo_precision"] in PRECISE_GEO and b["geo_precision"] in PRECISE_GEO
    if both_precise and pd.notna(a["lat"]) and pd.notna(b["lat"]):
        return _distance_m(a, b) <= MAX_DISTANCE_M
    return True


def _completeness(row: pd.Series) -> tuple[int, int, int, int]:
    """Sort key for the canonical record (higher is better; oldest first_seen breaks ties)."""
    return (
        int(row["geo_precision"] in PRECISE_GEO),
        int(pd.notna(row["rent_cold"])),
        int(bool(row.get("has_description"))),
        -int(pd.Timestamp(row["first_seen"]).value),
    )


def _cluster(frame: pd.DataFrame) -> list[int]:
    """Cluster id per row (positional) by complete linkage within PLZ blocks."""
    rows = [row for _, row in frame.iterrows()]
    cluster_of = list(range(len(rows)))
    members: dict[int, list[int]] = {i: [i] for i in range(len(rows))}
    blockable = frame["plz"].notna() & frame["area_m2"].notna()
    # .groups gives row labels (= positions in ``rows``); .indices would count within the subset.
    for positions in frame[blockable].groupby("plz").groups.values():
        ordered = sorted(positions, key=lambda i: rows[i]["area_m2"])
        for n, i in enumerate(ordered):
            for j in ordered[n + 1 :]:
                if rows[j]["area_m2"] - rows[i]["area_m2"] > AREA_TOLERANCE_M2:
                    break
                ci, cj = cluster_of[i], cluster_of[j]
                if ci == cj:
                    continue
                if all(is_same_flat(rows[x], rows[y]) for x in members[ci] for y in members[cj]):
                    for x in members[cj]:
                        cluster_of[x] = ci
                    members[ci] += members.pop(cj)
    return cluster_of


def find_duplicates(listings: pd.DataFrame) -> pd.DataFrame:
    """Add ``dup_cluster``, ``dup_size``, ``is_canonical`` and ``dup_portals`` columns."""
    frame = listings.reset_index(drop=True).copy()
    frame["street_key"] = frame["street"].map(
        lambda s: normalize_street(s) if isinstance(s, str) and not PLACE_ONLY.match(s) else ""
    )
    clusters = _cluster(frame)
    first = {c: i for i, c in reversed(list(enumerate(clusters)))}  # smallest position per id
    frame["dup_cluster"] = [
        f"{frame.at[first[c], 'portal']}:{frame.at[first[c], 'listing_id']}" for c in clusters
    ]
    frame["dup_size"] = frame.groupby("dup_cluster")["dup_cluster"].transform("size")
    frame["dup_portals"] = frame.groupby("dup_cluster")["portal"].transform(
        lambda p: ",".join(sorted(set(p)))
    )
    if "landlord_type" in frame:  # also on inberlinwohnen = state-owned, whatever other ads say
        public = frame["landlord_type"].eq("public")
        frame.loc[public.groupby(frame["dup_cluster"]).transform("any"), "landlord_type"] = "public"
    rank = frame.apply(_completeness, axis=1)
    canonical = rank.groupby(frame["dup_cluster"]).idxmax()
    frame["is_canonical"] = frame.index.isin(canonical.to_numpy())
    return frame.drop(columns=["street_key"])
