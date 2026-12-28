"""Command-line entry point: ``mietcheck <command>``."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Annotated

import httpx
import structlog
import typer

from mietcheck.collector.adapters import ADAPTERS
from mietcheck.collector.errors import CollectorError
from mietcheck.collector.http import PoliteClient
from mietcheck.collector.scheduler import CollectorLoop, PortalWorker
from mietcheck.collector.service import CollectionService
from mietcheck.historic.repository import HistoricRepository
from mietcheck.historic.service import HistoricService
from mietcheck.historic.wayback import WaybackClient
from mietcheck.logging_config import configure_logging
from mietcheck.reference.download import download_mietspiegel
from mietcheck.settings import Settings, get_settings
from mietcheck.storage.sqlite_repo import ListingRepository

log = structlog.get_logger(__name__)
app = typer.Typer(help="RentCheck Berlin pipeline.", no_args_is_help=True)
reference_app = typer.Typer(help="Official reference data.", no_args_is_help=True)
app.add_typer(reference_app, name="reference")
geo_app = typer.Typer(help="Geodata: Wohnlage addresses and boundaries.", no_args_is_help=True)
app.add_typer(geo_app, name="geo")
llm_app = typer.Typer(help="LLM feature extraction on the BHT GPUs.", no_args_is_help=True)
app.add_typer(llm_app, name="llm")
labels_app = typer.Typer(help="Hand-labelled evaluation set.", no_args_is_help=True)
app.add_typer(labels_app, name="labels")
historic_app = typer.Typer(help="Historic listings from the Wayback Machine.", no_args_is_help=True)
app.add_typer(historic_app, name="historic")

JsonLogs = Annotated[bool, typer.Option(help="Emit JSON log lines (cluster).")]
HISTORIC_BACKUP = "historic-latest.db"
HISTORIC_LOCAL = f"data/historic/{HISTORIC_BACKUP}"  # where scripts/sync_from_cluster.sh puts it


@contextmanager
def _services(
    settings: Settings, portals: list[str]
) -> Iterator[tuple[ListingRepository, list[CollectionService]]]:
    _check_portals(portals)
    repo = ListingRepository(settings.collector.resolve("db_path"))
    try:
        yield (
            repo,
            [
                CollectionService(ADAPTERS[p](_client(settings, ADAPTERS[p].stateless_http)), repo)
                for p in portals
            ],
        )
    finally:
        repo.close()


def _check_portals(portals: list[str]) -> None:
    unknown = set(portals) - ADAPTERS.keys()
    if unknown:
        raise typer.BadParameter(f"unknown portal(s): {', '.join(sorted(unknown))}")


def _client(settings: Settings, stateless: bool = False) -> PoliteClient:
    return PoliteClient(
        settings.user_agent,
        settings.http.timeout_s,
        settings.http.min_delay_s,
        settings.http.max_delay_s,
        stateless=stateless,
    )


def _worker_factory(settings: Settings, portal: str) -> Callable[[], PortalWorker]:
    """Build a worker with its own client and DB connection (created inside its thread)."""

    def build() -> PortalWorker:
        repo = ListingRepository(settings.collector.resolve("db_path"))
        adapter_cls = ADAPTERS[portal]
        service = CollectionService(
            adapter_cls(_client(settings, adapter_cls.stateless_http)), repo
        )
        return PortalWorker(service, repo, settings.collector)

    return build


@app.command()
def crawl(
    portal: Annotated[list[str], typer.Option(help="Portal(s); default: all configured.")] = [],  # noqa: B006
    max_pages: int = 2,
    full: Annotated[bool, typer.Option(help="Do not stop at the first known page.")] = False,
    details: Annotated[int, typer.Option(help="Detail pages to fetch afterwards.")] = 0,
    json_logs: JsonLogs = False,
) -> None:
    """Run one search crawl (and optionally details) for the given portals."""
    configure_logging(json_logs)
    settings = get_settings()
    with _services(settings, portal or settings.collector.portals) as (_, services):
        for service in services:
            service.crawl(max_pages, stop_when_known=not full)
            if details:
                service.fetch_details(details)


@app.command()
def collect(json_logs: JsonLogs = True) -> None:
    """Run the collector loop forever (cluster deployment)."""
    configure_logging(json_logs)
    settings = get_settings()
    portals = settings.collector.portals
    _check_portals(portals)
    repo = ListingRepository(settings.collector.resolve("db_path"))
    factories = [_worker_factory(settings, p) for p in portals]
    try:
        CollectorLoop(factories, repo, settings.collector).run_forever()
    finally:
        repo.close()


@app.command()
def process(
    db: Annotated[str | None, typer.Option(help="Collector DB; default: newest snapshot.")] = None,
    edition: int = 2026,
    llm_answers: Annotated[
        str | None, typer.Option(help="Directory with answers.jsonl from the GPU job.")
    ] = None,
) -> None:
    """Normalise, geocode and assess all listings -> ``data/processed/listings.parquet``."""
    import pandas as pd

    from mietcheck.extraction.regex_extractor import RegexExtractor
    from mietcheck.geo.wohnlage_index import WohnlageIndex
    from mietcheck.processing.pipeline import process_with_estimates
    from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path

    settings = get_settings()
    reference = settings.paths.resolve("reference")
    snapshots = sorted((settings.paths.resolve("raw").parent / "snapshots").glob("mietcheck-*.db"))
    db_path = Path(db) if db else snapshots[-1]
    index = WohnlageIndex(
        pd.read_parquet(settings.paths.resolve("interim") / "geo" / f"addresses_{edition}.parquet")
    )
    from mietcheck.extraction.llm_batch_io import read_answers
    from mietcheck.extraction.llm_extractor import PrecomputedLLMExtractor

    hilfe = load_orientierungshilfe(reference / f"spanneneinordnung_{edition}.yaml")
    llm = PrecomputedLLMExtractor(read_answers(Path(llm_answers)), hilfe) if llm_answers else None
    frame, priors = process_with_estimates(
        db_path,
        index,
        load_table(table_path(reference, edition)),
        hilfe,
        RegexExtractor(),
        llm,
    )
    target = settings.paths.resolve("processed") / "listings.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(target, index=False)
    (target.parent / "feature_priors.json").write_text(json.dumps(priors, indent=1))
    from mietcheck.analysis.coverage import coverage_report, read_runs

    coverage = coverage_report(
        read_runs(db_path), settings.collector.portals, settings.collector.cycle_minutes
    )
    (target.parent / "collection.json").write_text(json.dumps(coverage, indent=1))
    typer.echo(f"{len(frame)} listings from {db_path.name} -> {target}")


@app.command()
def analyse(
    processed: Annotated[
        str | None, typer.Option(help="Directory with listings.parquet; reports go here too.")
    ] = None,
    historic: Annotated[str, typer.Option(help="Historic database.")] = HISTORIC_LOCAL,
    geo: Annotated[str | None, typer.Option(help="Directory with boundary GeoJSONs.")] = None,
) -> None:
    """Analysis reports: model + SHAP, rents then and now, time on market, Mietspiegel change.

    Runs on the cluster after each processing run (CronJob ``mietcheck-analysis``).
    """
    from mietcheck.analysis.history import combine, history_report, load_historic
    from mietcheck.analysis.mietspiegel_change import change_report
    from mietcheck.analysis.model import model_report
    from mietcheck.analysis.time_on_market import time_on_market_report
    from mietcheck.analysis.views import VALUE_LABELS, assessed, load_listings
    from mietcheck.geo.boundaries import ortsteil_bezirk
    from mietcheck.reference.loader import load_table, table_path

    configure_logging(json_logs=False)
    settings = get_settings()
    out = Path(processed) if processed else settings.paths.resolve("processed")
    geo_dir = Path(geo) if geo else settings.paths.resolve("raw") / "geo"
    listings = load_listings(out / "listings.parquet")

    def write(name: str, report: object) -> None:
        (out / name).write_text(json.dumps(report, indent=1, ensure_ascii=False, default=str))
        typer.echo(f"-> {out / name}")

    write("model.json", model_report(assessed(listings), VALUE_LABELS))
    write("time_on_market.json", time_on_market_report(listings))
    reference = settings.paths.resolve("reference")
    regular = assessed(listings)
    write(
        "mietspiegel_change.json",
        change_report(
            regular[regular["category"] == "regular"],
            load_table(table_path(reference, 2024)),
            load_table(table_path(reference, 2026)),
        ),
    )
    if Path(historic).exists():
        both = combine(
            load_historic(Path(historic)),
            listings,
            ortsteil_bezirk(geo_dir / "ortsteile.geojson", geo_dir / "bezirke.geojson"),
        )
        write("rent_history.json", history_report(both))
    else:
        log.warning("analyse.no_historic_db", path=historic)


@app.command()
def robustness() -> None:
    """How sure are the main results? Uncertainty, other assumptions, tests and error checks."""
    import pandas as pd

    from mietcheck.analysis.robustness import robustness_report
    from mietcheck.analysis.views import load_listings
    from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path

    configure_logging(json_logs=False)
    paths = get_settings().paths
    processed, reference = paths.resolve("processed"), paths.resolve("reference")
    scores = pd.read_csv(processed / "cluster" / "extraction_eval.csv")
    pipeline = scores[(scores["extractor"] == "llm+regex") & (scores["support"] >= 10)]
    report = robustness_report(
        load_listings(processed / "listings.parquet"),
        json.loads((processed / "feature_priors.json").read_text()),
        (
            load_table(table_path(reference, 2026)),
            load_orientierungshilfe(reference / "spanneneinordnung_2026.yaml"),
        ),
        dict(zip(pipeline["field"], pipeline["precision"], strict=True)),
    )
    out = processed / "robustness.json"
    out.write_text(json.dumps(report, indent=1, ensure_ascii=False))
    typer.echo(f"-> {out}")


@app.command("validate-engine")
def validate_engine(
    n: int = 24,
    seed: int = 7,
    edition: int = 2026,
    like_online_tool: Annotated[
        bool, typer.Option(help="Ignore period restrictions, as the online query does.")
    ] = False,
) -> None:
    """Compare our engine with the official online Mietspiegel query on ``n`` random cases."""
    import pandas as pd

    from mietcheck.domain.legal import legal_rent
    from mietcheck.domain.models import FlatQuery, Region, Wohnlage
    from mietcheck.geo.addresses import ParsedAddress
    from mietcheck.geo.wohnlage_index import WohnlageIndex
    from mietcheck.reference.loader import load_orientierungshilfe, load_table, table_path
    from mietcheck.validation.abfrageservice import (
        ENERGY_OPTIONS,
        PERIOD_YEARS,
        AbfrageClient,
        sample_cases,
    )

    configure_logging(json_logs=False)
    settings = get_settings()
    reference = settings.paths.resolve("reference")
    table = load_table(table_path(reference, edition))
    hilfe = load_orientierungshilfe(reference / f"spanneneinordnung_{edition}.yaml")
    engine_hilfe = hilfe.model_copy(update={"enforce_periods": not like_online_tool})
    addresses = pd.read_parquet(
        settings.paths.resolve("interim") / "geo" / f"addresses_{edition}.parquet"
    )
    index = WohnlageIndex(addresses)
    client = AbfrageClient(PoliteClient(settings.user_agent, 30, 2, 4), hilfe)
    energy_ids = {fid for ids in ENERGY_OPTIONS.values() for fid in ids}
    rows = []
    for case in sample_cases(addresses, hilfe, n, seed):
        try:
            official = client.query(case)
        except (LookupError, ValueError, httpx.HTTPError) as exc:
            rows.append({**case.model_dump(), "error": str(exc)})
            continue
        geo = index.resolve(ParsedAddress(street=case.street, number=str(case.number)))
        features: dict[str, bool | None] = {fid: False for fid in hilfe.all_feature_ids()}
        features.update({fid: True for fid in case.features + ENERGY_OPTIONS[case.energy_option]})
        for fid in energy_ids - set(ENERGY_OPTIONS[case.energy_option]):
            features[fid] = False
        year = PERIOD_YEARS[case.period]
        query = FlatQuery(
            area_m2=case.area_m2,
            year_min=year,
            year_max=year,
            wohnlagen=frozenset({Wohnlage(official.wohnlage)}),
            regions=frozenset({Region(official.region)}),
            wendewohnung=False,
            features=features,
        )
        ours = legal_rent(query, table, engine_hilfe)
        cell = ours.cells[0] if len(ours.cells) == 1 else None
        rows.append(
            {
                **case.model_dump(exclude={"features"}),
                "n_features": len(case.features),
                "official_wohnlage": official.wohnlage,
                "our_wohnlage": "/".join(sorted(w.value for w in geo.wohnlagen)),
                "official_cell": f"{official.lower:.2f}/{official.mean:.2f}/{official.upper:.2f}",
                "our_cell": f"{cell.lower:.2f}/{cell.mean:.2f}/{cell.upper:.2f}" if cell else None,
                "official_ovm": official.ovm,
                "our_ovm": round(ours.ovm.low, 2) if ours.ovm else None,
            }
        )
    frame = pd.DataFrame(rows)
    mode = "online_mode" if like_online_tool else "brochure_mode"
    target = settings.paths.resolve("processed") / f"validation_abfrageservice_{mode}.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(target, index=False)
    ok = frame.dropna(subset=["our_ovm"])
    typer.echo(frame.drop(columns=["street", "number"], errors="ignore").to_string())
    typer.echo(
        f"\n{len(ok)}/{len(frame)} compared | OVM equal (±0.01): "
        f"{((ok.official_ovm - ok.our_ovm).abs() <= 0.01).sum()} | "
        f"cell equal: {(ok.official_cell == ok.our_cell).sum()} | "
        f"Wohnlage equal: {(ok.official_wohnlage == ok.our_wohnlage).sum()}"
    )


def _llm_dir(settings: Settings) -> Path:
    return settings.collector.resolve("backup_dir") / "llm"


@llm_app.command("export")
def llm_export(db: str | None = None, edition: int = 2026) -> None:
    """Write extraction requests for new listings to the shared volume (``backup/llm``)."""
    from mietcheck.extraction.llm_batch_io import export_requests
    from mietcheck.processing.pipeline import iter_listings
    from mietcheck.reference.loader import load_orientierungshilfe

    settings = get_settings()
    hilfe = load_orientierungshilfe(
        settings.paths.resolve("reference") / f"spanneneinordnung_{edition}.yaml"
    )
    db_path = Path(db) if db else settings.collector.resolve("db_path")
    count = export_requests(iter_listings(db_path), hilfe, _llm_dir(settings))
    typer.echo(f"{count} requests -> {_llm_dir(settings)}")


@app.command()
def nightly(
    backup_root: Annotated[str, typer.Option(help="Mount point of the shared volume.")] = "/backup",
    edition: int = 2026,
    json_logs: JsonLogs = True,
) -> None:
    """Nightly cluster job: LLM export + full processing from the newest DB backup."""
    from mietcheck.jobs.nightly import NightlyPaths, run_nightly

    configure_logging(json_logs)
    settings = get_settings()
    root = Path(backup_root)
    paths = NightlyPaths(
        backup_root=root, work=root / "work", reference=settings.paths.resolve("reference")
    )
    client = PoliteClient(settings.user_agent, 120, 1, 2)
    try:
        summary = run_nightly(client, paths, edition, settings.collector)
        typer.echo(json.dumps(summary, indent=2, default=str))
    finally:
        client.close()


@labels_app.command("sample")
def labels_sample(n: int = 120, seed: int = 42, db: str | None = None) -> None:
    """Draw the labelling sample (texts stay local in data/labels/sample.parquet)."""
    from mietcheck.labels.sample import draw_sample

    settings = get_settings()
    snapshots = sorted((settings.paths.resolve("raw").parent / "snapshots").glob("mietcheck-*.db"))
    frame = draw_sample(Path(db) if db else snapshots[-1], n, seed)
    target = settings.paths.resolve("raw").parent / "labels" / "sample.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(target, index=False)
    typer.echo(f"{len(frame)} listings -> {target}")
    typer.echo(frame["portal"].value_counts().to_string())


@labels_app.command("silver-export")
def labels_silver_export() -> None:
    """Write requests for the silver-standard labeller (copy to the cluster afterwards)."""
    import pandas as pd

    from mietcheck.labels.silver import export

    labels_dir = get_settings().paths.resolve("raw").parent / "labels"
    count = export(pd.read_parquet(labels_dir / "sample.parquet"), labels_dir / "silver")
    typer.echo(f"{count} requests -> {labels_dir / 'silver'}")


@labels_app.command("silver-import")
def labels_silver_import(answers: str = "data/labels/silver/answers.jsonl") -> None:
    """Turn the labeller's answers into data/labels/labels_qwen72b.csv."""
    from mietcheck.labels.schema import write_labels
    from mietcheck.labels.silver import ANNOTATOR, to_label_rows

    labels_dir = get_settings().paths.resolve("raw").parent / "labels"
    rows = to_label_rows(Path(answers))
    write_labels(labels_dir / f"labels_{ANNOTATOR}.csv", rows)
    typer.echo(f"{len(rows)} silver labels -> labels_{ANNOTATOR}.csv")


@labels_app.command("review-apply")
def labels_review_apply() -> None:
    """Build labels_reviewed.csv = silver labels + review_corrections.csv."""
    from mietcheck.labels.review import (
        REVIEWED_ANNOTATOR,
        apply_corrections,
        read_corrections,
    )
    from mietcheck.labels.schema import read_labels, write_labels
    from mietcheck.labels.silver import ANNOTATOR

    labels_dir = get_settings().paths.resolve("raw").parent / "labels"
    corrections = read_corrections(labels_dir / "review_corrections.csv")
    reviewed = apply_corrections(read_labels(labels_dir / f"labels_{ANNOTATOR}.csv"), corrections)
    write_labels(labels_dir / f"labels_{REVIEWED_ANNOTATOR}.csv", reviewed)
    typer.echo(f"{len(reviewed)} listings, {len(corrections)} corrections applied")


@labels_app.command("evaluate")
def labels_evaluate(
    annotator: str = "melisa",
    second: Annotated[str | None, typer.Option(help="Second annotator for agreement.")] = None,
    llm_answers: str = "data/interim/llm",
    edition: int = 2026,
) -> None:
    """Precision/recall of regex and LLM extraction against your labels."""
    import pandas as pd

    from mietcheck.labels.evaluate import cohens_kappa
    from mietcheck.labels.run import evaluate_extractors
    from mietcheck.labels.schema import read_labels
    from mietcheck.reference.loader import load_orientierungshilfe

    settings = get_settings()
    labels_dir = settings.paths.resolve("raw").parent / "labels"
    labels = read_labels(labels_dir / f"labels_{annotator}.csv")
    if not labels:
        raise typer.BadParameter(f"no labels for annotator {annotator!r}")
    hilfe = load_orientierungshilfe(
        settings.paths.resolve("reference") / f"spanneneinordnung_{edition}.yaml"
    )
    table, diffs, covered = evaluate_extractors(
        labels, pd.read_parquet(labels_dir / "sample.parquet"), Path(llm_answers), hilfe
    )
    typer.echo(f"{len(labels)} labelled, {covered} with an LLM answer")
    out = settings.paths.resolve("processed")
    out.mkdir(parents=True, exist_ok=True)
    table.to_csv(out / f"extraction_eval_{annotator}.csv", index=False)
    diffs.to_csv(out / f"extraction_disagreements_{annotator}.csv", index=False)
    typer.echo(table.pivot(index="field", columns="extractor", values="f1").round(2).to_string())
    if second:
        kappa = cohens_kappa(labels, read_labels(labels_dir / f"labels_{second}.csv"))
        typer.echo(kappa.round(2).to_string(index=False))


@app.command("refetch-incomplete")
def refetch_incomplete(portal: str = "kleinanzeigen", required_key: str = "details") -> None:
    """Queue detail pages again whose stored content lacks ``required_key``."""
    settings = get_settings()
    repo = ListingRepository(settings.collector.resolve("db_path"))
    try:
        ids = repo.incomplete_details(portal, required_key)
        typer.echo(f"{portal}: {repo.reset_details(portal, ids)} detail pages queued again")
    finally:
        repo.close()


@app.command()
def backup() -> None:
    """Back up the collector database to the backup directory now."""
    from datetime import UTC, datetime

    settings = get_settings()
    repo = ListingRepository(settings.collector.resolve("db_path"))
    try:
        target = (
            settings.collector.resolve("backup_dir")
            / f"mietcheck-{datetime.now(UTC):%Y%m%d-%H%M}.db"
        )
        repo.backup_to(target)
        typer.echo(f"backup -> {target}")
    finally:
        repo.close()


@app.command()
def status() -> None:
    """Print collection statistics from the database."""
    settings = get_settings()
    repo = ListingRepository(settings.collector.resolve("db_path"))
    try:
        typer.echo(json.dumps(repo.stats(), indent=2, ensure_ascii=False))
    finally:
        repo.close()


@contextmanager
def _historic(settings: Settings) -> Iterator[tuple[HistoricRepository, WaybackClient]]:
    cfg = settings.historic
    client = PoliteClient(settings.user_agent, 60, cfg.min_delay_s, cfg.max_delay_s)
    repo = HistoricRepository(cfg.resolve_db())
    try:
        yield repo, WaybackClient(client)
    finally:
        repo.close()
        client.close()


@historic_app.command("enumerate")
def historic_enumerate(json_logs: JsonLogs = False) -> None:
    """Queue all archived captures for the configured URL prefixes."""
    configure_logging(json_logs)
    settings = get_settings()
    with _historic(settings) as (repo, wayback):
        for source, cfg in settings.historic.sources.items():
            repo.purge_pending_without(source, cfg.must_contain)
            for prefix in cfg.prefixes:
                HistoricService(source, wayback, repo).enumerate(prefix, cfg.must_contain)


@historic_app.command("process")
def historic_process(limit: int = 100, json_logs: JsonLogs = False) -> None:
    """Download and parse up to ``limit`` pending captures per source."""
    configure_logging(json_logs)
    settings = get_settings()
    with _historic(settings) as (repo, wayback):
        for source in settings.historic.sources:
            HistoricService(source, wayback, repo).process(limit)


@historic_app.command("run")
def historic_run(json_logs: JsonLogs = True, repeat_hours: float = 24) -> None:
    """Process queued captures, back up, re-enumerate when drained; repeat forever (cluster)."""
    configure_logging(json_logs)
    settings = get_settings()
    cfg = settings.historic
    backup_dir = settings.collector.resolve("backup_dir")
    with _historic(settings) as (repo, wayback):
        services = {s: HistoricService(s, wayback, repo) for s in cfg.sources}
        while True:
            # Re-list the archive only when the queue is drained: listing is the heaviest
            # request and the first to be rate-limited.
            for source, source_cfg in cfg.sources.items():
                if repo.pending(source, 1):
                    continue
                repo.purge_pending_without(source, source_cfg.must_contain)
                for prefix in source_cfg.prefixes:
                    try:
                        services[source].enumerate(prefix, source_cfg.must_contain)
                    except (CollectorError, httpx.HTTPError) as exc:
                        # Archive unavailable: process what is queued, enumerate again later.
                        log.warning("historic.enumerate_failed", prefix=prefix, error=str(exc))
            last_backup = time.monotonic()
            while any(repo.pending(source, 1) for source in services):
                for service in services.values():
                    service.process(cfg.batch_size)
                # Back up during long runs too: a single rate-limited capture can keep the
                # queue from draining for days.
                if time.monotonic() - last_backup >= settings.collector.backup_every_hours * 3600:
                    repo.backup_to(backup_dir / HISTORIC_BACKUP)
                    last_backup = time.monotonic()
                time.sleep(cfg.pause_minutes * 60)
            repo.backup_to(backup_dir / HISTORIC_BACKUP)
            typer.echo(json.dumps(repo.stats()))
            time.sleep(repeat_hours * 3600)


@historic_app.command("requeue")
def historic_requeue(status: str = "empty") -> None:
    """Re-process captures with the given status (after adding or fixing a parser)."""
    settings = get_settings()
    repo = HistoricRepository(settings.historic.resolve_db())
    try:
        for source in settings.historic.sources:
            typer.echo(f"{source}: {repo.requeue(source, status)} captures requeued")
    finally:
        repo.close()


@historic_app.command("status")
def historic_status() -> None:
    """Print capture and listing counts per year."""
    settings = get_settings()
    repo = HistoricRepository(settings.historic.resolve_db())
    try:
        typer.echo(json.dumps(repo.stats(), indent=2))
    finally:
        repo.close()


@reference_app.command("download")
def reference_download() -> None:
    """Download Mietspiegel brochures, tables and street directories."""
    configure_logging(json_logs=False)
    settings = get_settings()
    reference = settings.paths.resolve("reference")
    client = _client(settings)
    try:
        download_mietspiegel(
            client,
            reference / "sources.yaml",
            settings.paths.resolve("raw") / "reference",
            reference / "checksums.yaml",
        )
    finally:
        client.close()


@reference_app.command("build")
def reference_build(edition: list[int] = [2026]) -> None:  # noqa: B006
    """Parse downloaded Mietspiegel PDFs into ``data/reference/mietspiegel_<edition>.csv``."""
    # Imported here so the collector does not load the PDF stack.
    from mietcheck.reference.loader import table_path, write_table_csv
    from mietcheck.reference.mietspiegel_pdf import parse_pdf

    settings = get_settings()
    raw = settings.paths.resolve("raw") / "reference"
    for year in edition:
        source = raw / str(year) / "table.pdf"
        if not source.exists():
            source = raw / str(year) / "brochure.pdf"
        rows = parse_pdf(source, year)
        target = table_path(settings.paths.resolve("reference"), year)
        write_table_csv(rows, target)
        typer.echo(f"{year}: {len(rows)} cells from {source.name} -> {target.name}")


WOHNLAGE_WFS = "https://gdi.berlin.de/services/wfs/wohnlagenadr{edition}"


@geo_app.command("wohnlage")
def geo_wohnlage(edition: int = 2026) -> None:
    """Download all Wohnlage addresses of an edition to ``data/raw/geo/``."""
    import pandas as pd

    from mietcheck.geo.wfs import iter_features

    configure_logging(json_logs=False)
    settings = get_settings()
    client = PoliteClient(settings.user_agent, 120, 1, 2)
    try:
        url = WOHNLAGE_WFS.format(edition=edition)
        type_name = f"wohnlagenadr{edition}:wohnlagenadr{edition}"
        frame = pd.DataFrame(iter_features(client, url, type_name))
    finally:
        client.close()
    target = settings.paths.resolve("raw") / "geo" / f"wohnlage_{edition}.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    frame.to_parquet(target, index=False)
    typer.echo(f"{len(frame)} addresses -> {target}")
    typer.echo(frame["wol"].value_counts().to_string())
    typer.echo(frame["stadtteil"].value_counts(dropna=False).to_string())


@geo_app.command("boundaries")
def geo_boundaries() -> None:
    """Download Ortsteile, Bezirke and LOR boundaries to ``data/raw/geo/``."""
    from mietcheck.geo.boundaries import LAYERS, download_layer

    settings = get_settings()
    client = PoliteClient(settings.user_agent, 120, 1, 2)
    try:
        for name in LAYERS:
            typer.echo(
                f"{name} -> {download_layer(client, name, settings.paths.resolve('raw') / 'geo')}"
            )
    finally:
        client.close()


@geo_app.command("addresses")
def geo_addresses(edition: int = 2026) -> None:
    """Join Ortsteil and LOR ids onto the Wohnlage addresses (``data/interim/geo/``)."""
    import geopandas as gpd
    import pandas as pd

    from mietcheck.geo.boundaries import enrich_addresses

    settings = get_settings()
    raw = settings.paths.resolve("raw") / "geo"
    enriched = enrich_addresses(
        pd.read_parquet(raw / f"wohnlage_{edition}.parquet"),
        gpd.read_file(raw / "ortsteile.geojson"),
        gpd.read_file(raw / "lor_planungsraeume.geojson"),
    )
    target = settings.paths.resolve("interim") / "geo" / f"addresses_{edition}.parquet"
    target.parent.mkdir(parents=True, exist_ok=True)
    enriched.to_parquet(target, index=False)
    missing = enriched["ortsteil"].isna().sum(), enriched["plr_id"].isna().sum()
    typer.echo(
        f"{len(enriched)} addresses -> {target} (no Ortsteil: {missing[0]}, no LOR: {missing[1]})"
    )


if __name__ == "__main__":
    app()
