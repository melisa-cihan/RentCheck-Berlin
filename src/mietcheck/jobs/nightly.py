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

from mietcheck.analysis.coverage import coverage_report, read_runs
from mietcheck.collector.http import PoliteClient
from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.llm_batch_io import export_requests, read_answers
from mietcheck.extraction.llm_extractor import PrecomputedLLMExtractor
from mietcheck.extraction.regex_extractor import RegexExtractor
from mietcheck.geo.boundaries import download_layer, enrich_addresses
from mietcheck.geo.wfs import iter_features
from mietcheck.geo.wohnlage_index import WohnlageIndex
from mietcheck.labels.review import REVIEWED_ANNOTATOR, apply_corrections, read_corrections
from mietcheck.labels.run import evaluate_extractors
from mietcheck.labels.schema import write_labels
from mietcheck.labels.silver import to_label_rows
from mietcheck.processing.pipeline import iter_listings, process_with_estimates
from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path
from mietcheck.settings import CollectorSettings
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

    @property
    def labels(self) -> Path:
        return self.backup_root / "labels"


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


BOUNDARY_LAYERS = ("ortsteile", "lor_planungsraeume", "bezirke", "lor_bezirksregionen")


def ensure_boundaries(client: PoliteClient, geo_dir: Path) -> None:
    """Download missing boundary layers (enrichment, analysis job and the cluster app)."""
    geo_dir.mkdir(parents=True, exist_ok=True)
    for name in BOUNDARY_LAYERS:
        if not (geo_dir / f"{name}.geojson").exists():
            download_layer(client, name, geo_dir)


def ensure_addresses(client: PoliteClient, work: Path, edition: int) -> Path:
    """Download and enrich the Wohnlage address list once; return its path."""
    geo_dir = work / "geo"
    ensure_boundaries(client, geo_dir)
    target = geo_dir / f"addresses_{edition}.parquet"
    if target.exists():
        return target
    url = WOHNLAGE_WFS.format(edition=edition)
    type_name = f"wohnlagenadr{edition}:wohnlagenadr{edition}"
    addresses = pd.DataFrame(iter_features(client, url, type_name))
    enriched = enrich_addresses(
        addresses,
        gpd.read_file(geo_dir / "ortsteile.geojson"),
        gpd.read_file(geo_dir / "lor_planungsraeume.geojson"),
    )
    enriched.to_parquet(target, index=False)
    return target


def run_nightly(
    client: PoliteClient,
    paths: NightlyPaths,
    edition: int = 2026,
    collector: CollectorSettings | None = None,
) -> dict[str, object]:
    """Export LLM requests and rebuild the processed listings table."""
    db_path = newest_backup(paths.backup_root)
    hilfe = load_orientierungshilfe(paths.reference / f"spanneneinordnung_{edition}.yaml")
    exported = export_requests(iter_listings(db_path), hilfe, paths.llm)
    index = WohnlageIndex(pd.read_parquet(ensure_addresses(client, paths.work, edition)))
    answers = read_answers(paths.llm)
    frame, priors = process_with_estimates(
        db_path,
        index,
        load_table(table_path(paths.reference, edition)),
        hilfe,
        RegexExtractor(),
        PrecomputedLLMExtractor(answers, hilfe),
    )
    paths.processed.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(paths.processed / "listings.parquet", index=False)
    (paths.processed / "feature_priors.json").write_text(json.dumps(priors, indent=1))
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
    summary["extraction_eval"] = _evaluate_if_labelled(paths, hilfe)
    if collector is not None:
        coverage = coverage_report(read_runs(db_path), collector.portals, collector.cycle_minutes)
        (paths.processed / "collection.json").write_text(json.dumps(coverage, indent=1))
        summary["collection_coverage"] = coverage["coverage"]
    (paths.processed / "nightly_summary.json").write_text(
        json.dumps(summary, indent=2, default=str), encoding="utf-8"
    )
    log.info("nightly.done", **{k: v for k, v in summary.items() if k != "rent_class"})
    return summary


def _evaluate_if_labelled(paths: NightlyPaths, hilfe: Orientierungshilfe) -> str:
    """Score the extractors against silver labels once the labelling job has finished."""
    answers, sample_path = paths.labels / "answers.jsonl", paths.labels / "sample.parquet"
    if not (answers.exists() and sample_path.exists()):
        return "skipped: no silver labels yet"
    corrections = read_corrections(paths.reference.parent / "labels" / "review_corrections.csv")
    labels = apply_corrections(to_label_rows(answers), corrections)
    table, diffs, covered = evaluate_extractors(
        labels, pd.read_parquet(sample_path), paths.llm, hilfe
    )
    write_labels(paths.labels / f"labels_{REVIEWED_ANNOTATOR}.csv", labels)
    table.to_csv(paths.processed / "extraction_eval.csv", index=False)
    diffs.to_csv(paths.processed / "extraction_disagreements.csv", index=False)
    return (
        f"{len(labels)} reviewed labels ({len(corrections)} corrections), {covered} with LLM "
        f"answer, {len(diffs)} disagreements"
    )
