"""``mietcheck process``: collector database -> one analysable table (Parquet)."""

from __future__ import annotations

import gzip
import json
import sqlite3
from collections.abc import Iterator
from datetime import datetime
from pathlib import Path
from typing import Any

import pandas as pd

from mietcheck.domain.mietspiegel import MietspiegelTable
from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.base import FeatureExtractor
from mietcheck.extraction.llm_extractor import PrecomputedLLMExtractor, merge
from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.processing.assess import Assessment, assess
from mietcheck.processing.dedup import find_duplicates
from mietcheck.processing.normalize import NormalizedListing, normalize


def iter_listings(db_path: Path) -> Iterator[NormalizedListing]:
    """Read all listings (with their detail content) from a collector database."""
    conn = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    try:
        details = {
            (portal, listing_id): json.loads(gzip.decompress(blob))
            for portal, listing_id, blob in conn.execute(
                "SELECT portal, listing_id, content_gz FROM details"
            )
        }
        rows = conn.execute(
            """SELECT portal, listing_id, url, first_seen, last_seen, times_seen, summary_json
               FROM listings"""
        )
        for portal, listing_id, url, first_seen, last_seen, times_seen, summary in rows:
            yield normalize(
                portal,
                listing_id,
                url,
                (datetime.fromisoformat(first_seen), datetime.fromisoformat(last_seen), times_seen),
                json.loads(summary),
                details.get((portal, listing_id)),
            )
    finally:
        conn.close()


def _row(listing: NormalizedListing, geo: Any, assessment: Assessment) -> dict[str, Any]:
    record = listing.model_dump(exclude={"location", "description"})
    record.update(
        {
            "has_description": bool(listing.description),
            "street": listing.location.address.street,
            "plz": geo.plz or listing.location.address.plz,
            "geo_precision": geo.precision,
            "wohnlage": next(iter(geo.wohnlagen)).value if len(geo.wohnlagen) == 1 else None,
            "n_wohnlagen": len(geo.wohnlagen),
            "region": next(iter(geo.regions)).value if len(geo.regions) == 1 else None,
            "bezirk": geo.bezirk,
            "ortsteil": geo.ortsteil,
            "plr_id": geo.plr_id,
            "lat": geo.lat,
            "lon": geo.lon,
            "category": assessment.category,
            "furnished": assessment.furnished,
            "temporary": assessment.temporary,
            "exclusion_reason": assessment.exclusion_reason,
        }
    )
    record["query_json"] = assessment.query.model_dump_json() if assessment.query else None
    legal, cls = assessment.legal, assessment.classification
    if legal is not None:
        record.update(
            {
                "in_scope": legal.in_scope,
                "out_of_scope_reason": "; ".join(legal.reasons_out_of_scope) or None,
                "exempt_new_build": legal.exempt_new_build,
                "n_cells": len(legal.cells),
                "ovm_low": legal.ovm.low if legal.ovm else None,
                "ovm_high": legal.ovm.high if legal.ovm else None,
                "cap_low": legal.cap.low if legal.cap else None,
                "cap_high": legal.cap.high if legal.cap else None,
            }
        )
    if cls is not None:
        record.update(
            {
                "rent_class": cls.rent_class.value,
                "ratio_low": cls.ratio.low if cls.ratio else None,
                "ratio_high": cls.ratio.high if cls.ratio else None,
                "excess_low": cls.excess_eur_month.low if cls.excess_eur_month else None,
                "excess_high": cls.excess_eur_month.high if cls.excess_eur_month else None,
                "severity": cls.severity,
            }
        )
    return record


def process(
    db_path: Path,
    index: WohnlageIndex,
    table: MietspiegelTable,
    hilfe: Orientierungshilfe,
    extractor: FeatureExtractor,
    llm: PrecomputedLLMExtractor | None = None,
) -> pd.DataFrame:
    """Normalise, geocode, extract and assess every listing of ``db_path``.

    With ``llm``, LLM answers are merged over the baseline extractor where available.
    """
    records = []
    for listing in iter_listings(db_path):
        location = listing.location
        geo = index.resolve(location.address, location.lat, location.lon, location.raw_text)
        text = extractor.extract(listing.title, listing.description)
        used_llm = llm is not None and llm.has_answer(listing.portal, listing.listing_id)
        if llm is not None and used_llm:
            llm.select(listing.portal, listing.listing_id)
            text = merge(text, llm.extract(listing.title, listing.description))
        record = _row(listing, geo, assess(listing, geo, text, table, hilfe))
        record.update(
            {
                "extractor": "llm+regex" if used_llm else extractor.name,
                "n_features_known": len(text.mietspiegel),
                "comprehensive_modernisation": text.comprehensive_modernisation,
            }
        )
        records.append(record)
    return find_duplicates(pd.DataFrame.from_records(records))


def process_with_estimates(
    db_path: Path,
    index: WohnlageIndex,
    table: MietspiegelTable,
    hilfe: Orientierungshilfe,
    extractor: FeatureExtractor,
    llm: PrecomputedLLMExtractor | None = None,
) -> tuple[pd.DataFrame, dict[str, float]]:
    """Full processing incl. duplicates and probabilistic estimates; returns (table, priors)."""
    from mietcheck.analysis.probabilistic import add_probabilistic, estimate_priors

    frame = process(db_path, index, table, hilfe, extractor, llm)
    priors = estimate_priors(frame, hilfe)
    return add_probabilistic(frame, table, hilfe, priors), priors
