"""Draw the labelling sample from a collector database."""

from __future__ import annotations

import random
from collections import defaultdict
from pathlib import Path

import pandas as pd

from mietcheck.processing.pipeline import iter_listings

MIN_DESCRIPTION_CHARS = 600  # excludes truncated search-page teasers (Immowelt)


def draw_sample(db_path: Path, n: int, seed: int = 42) -> pd.DataFrame:
    """Up to ``n`` listings with a real description, spread evenly over portals."""
    by_portal: dict[str, list[dict[str, str]]] = defaultdict(list)
    for listing in iter_listings(db_path):
        if len((listing.description or "").strip()) >= MIN_DESCRIPTION_CHARS:
            by_portal[listing.portal].append(
                {
                    "portal": listing.portal,
                    "listing_id": listing.listing_id,
                    "url": listing.url,
                    "title": listing.title or "",
                    "description": listing.description or "",
                }
            )
    rng = random.Random(seed)
    per_portal = max(1, n // max(1, len(by_portal)))
    rows: list[dict[str, str]] = []
    leftovers: list[dict[str, str]] = []
    for portal in sorted(by_portal):
        items = by_portal[portal]
        rng.shuffle(items)
        rows += items[:per_portal]
        leftovers += items[per_portal:]
    rng.shuffle(leftovers)
    rows += leftovers[: max(0, n - len(rows))]
    return pd.DataFrame(rows).sample(frac=1, random_state=seed).reset_index(drop=True)
