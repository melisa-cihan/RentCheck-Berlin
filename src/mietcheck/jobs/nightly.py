"""Nightly processing on the cluster, independent of any laptop.

Runs in a CronJob that mounts only the shared backup volume (CephFS): takes the newest
database backup, exports LLM requests for new listings and rebuilds the processed table with
all LLM answers available so far.
"""

from __future__ import annotations

import json
import sqlite3
from dataclasses import dataclass
from pathlib import Path

import geopandas as gpd
import pandas as pd
import structlog

from mietcheck.collector.http import PoliteClient
from mietcheck.extraction.llm_batch_io import export_requests, read_answers
from mietcheck.extraction.llm_extractor import PrecomputedLLMExtractor
from mietcheck.extraction.regex_extractor import RegexExtractor
from mietcheck.geo.boundaries import LAYERS, download_layer, enrich_addresses
from mietcheck.geo.wfs import iter_features
from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.processing.pipeline import iter_listings, process
from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path
from mietcheck.storage.sqlite_repo import utcnow

log = structlog.get_logger(__name__)
WOHNLAGE_WFS = "https://gdi.berlin.de/services/wfs/wohnlagenadr{edition}"


@dataclass(frozen=True)
class NightlyPaths:
    """Locations on the shared volume."""

    backup_root: Path  # DB backups written by the collector
    work: Path  # geo cache etc.
    reference: Path  # committed reference data

    @property
    def llm(self) -> Path:
        return self.backup_root / "llm"

    @property
    def processed(self) -> Path:
        return self.backup_root / "processed"


def newest_backup(backup_root: Path) -> Path:
    """Most recent collector database backup that contains listings."""
    backups = sorted(backup_root.glob("mietcheck-*.db"), reverse=True)
    for backup in backups:
        if _count_listings(backup) > 0:
            return backup
    raise FileNotFoundError(f"no non-empty database backup in {backup_root}")


def _count_listings(path: Path) -> int:
    try:
        with sqlite3.connect(f"file:{path}?mode=ro", uri=True) as conn:
            return int(conn.execute("SELECT COUNT(*) FROM listings").fetchone()[0])
    except sqlite3.Error:
        return 0


def ensure_addresses(client: PoliteClient, work: Path, edition: int) -> Path:
    """Download and enrich the Wohnlage address list once; return its path."""
    target = work / "geo" / f"addresses_{edition}.parquet"
    if target.exists():
        return target
    geo_dir = work / "geo"
    geo_dir.mkdir(parents=True, exist_ok=True)
    url = WOHNLAGE_WFS.format(edition=edition)
    type_name = f"wohnlagenadr{edition}:wohnlagenadr{edition}"
    addresses = pd.DataFrame(iter_features(client, url, type_name))
    for name in ("ortsteile", "lor_planungsraeume"):
        if not (geo_dir / f"{name}.geojson").exists() and name in LAYERS:
            download_layer(client, name, geo_dir)
    enriched = enrich_addresses(
        addresses,
        gpd.read_file(geo_dir / "ortsteile.geojson"),
        gpd.read_file(geo_dir / "lor_planungsraeume.geojson"),
    )
    enriched.to_parquet(target, index=False)
    return target


def run_nightly(
    client: PoliteClient, paths: NightlyPaths, edition: int = 2026
) -> dict[str, object]:
    """Export LLM requests and rebuild the processed listings table."""
    db_path = newest_backup(paths.backup_root)
    hilfe = load_orientierungshilfe(paths.reference / f"spanneneinordnung_{edition}.yaml")
    exported = export_requests(iter_listings(db_path), hilfe, paths.llm)
    index = WohnlageIndex(pd.read_parquet(ensure_addresses(client, paths.work, edition)))
    answers = read_answers(paths.llm)
    frame = process(
        db_path,
        index,
        load_table(table_path(paths.reference, edition)),
        hilfe,
        RegexExtractor(),
        PrecomputedLLMExtractor(answers, hilfe),
    )
    paths.processed.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(paths.processed / "listings.parquet", index=False)
    summary: dict[str, object] = {
        "finished_at": utcnow(),
        "database": db_path.name,
        "listings": len(frame),
        "llm_requests_exported": exported,
        "llm_answers_available": len(answers),
        "rent_class": frame["rent_class"].value_counts(dropna=False).to_dict()
        if "rent_class" in frame
        else {},
    }
    (paths.processed / "nightly_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    log.info("nightly.done", **{k: v for k, v in summary.items() if k != "rent_class"})
    return summary
