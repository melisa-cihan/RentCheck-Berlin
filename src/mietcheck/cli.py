"""Command-line entry point: ``mietcheck <command>``."""

from __future__ import annotations

import json
import time
from collections.abc import Callable, Iterator
from contextlib import contextmanager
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
from mietcheck.settings import Settings, get_settings
from mietcheck.storage.sqlite_repo import ListingRepository

log = structlog.get_logger(__name__)
app = typer.Typer(help="MietCheck Berlin pipeline.", no_args_is_help=True)
historic_app = typer.Typer(help="Historic listings from the Wayback Machine.", no_args_is_help=True)
app.add_typer(historic_app, name="historic")

JsonLogs = Annotated[bool, typer.Option(help="Emit JSON log lines (cluster).")]


@contextmanager
def _services(
    settings: Settings, portals: list[str]
) -> Iterator[tuple[ListingRepository, list[CollectionService]]]:
    _check_portals(portals)
    client = _client(settings)
    repo = ListingRepository(settings.collector.resolve("db_path"))
    try:
        yield repo, [CollectionService(ADAPTERS[p](client), repo) for p in portals]
    finally:
        repo.close()
        client.close()


def _check_portals(portals: list[str]) -> None:
    unknown = set(portals) - ADAPTERS.keys()
    if unknown:
        raise typer.BadParameter(f"unknown portal(s): {', '.join(sorted(unknown))}")


def _client(settings: Settings) -> PoliteClient:
    return PoliteClient(
        settings.user_agent,
        settings.http.timeout_s,
        settings.http.min_delay_s,
        settings.http.max_delay_s,
    )


def _worker_factory(settings: Settings, portal: str) -> Callable[[], PortalWorker]:
    """Build a worker with its own client and DB connection (created inside its thread)."""

    def build() -> PortalWorker:
        repo = ListingRepository(settings.collector.resolve("db_path"))
        service = CollectionService(ADAPTERS[portal](_client(settings)), repo)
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
            while any(repo.pending(source, 1) for source in services):
                for service in services.values():
                    service.process(cfg.batch_size)
                time.sleep(cfg.pause_minutes * 60)
            repo.backup_to(backup_dir / "historic-latest.db")
            typer.echo(json.dumps(repo.stats()))
            time.sleep(repeat_hours * 3600)


@historic_app.command("status")
def historic_status() -> None:
    """Print capture and listing counts per year."""
    settings = get_settings()
    repo = HistoricRepository(settings.historic.resolve_db())
    try:
        typer.echo(json.dumps(repo.stats(), indent=2))
    finally:
        repo.close()


if __name__ == "__main__":
    app()
