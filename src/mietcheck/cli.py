"""Command-line entry point: ``mietcheck <command>``."""

from __future__ import annotations

import json
from collections.abc import Callable, Iterator
from contextlib import contextmanager
from typing import Annotated

import typer

from mietcheck.collector.adapters import ADAPTERS
from mietcheck.collector.http import PoliteClient
from mietcheck.collector.scheduler import CollectorLoop, PortalWorker
from mietcheck.collector.service import CollectionService
from mietcheck.logging_config import configure_logging
from mietcheck.settings import Settings, get_settings
from mietcheck.storage.sqlite_repo import ListingRepository

app = typer.Typer(help="MietCheck Berlin pipeline.", no_args_is_help=True)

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


if __name__ == "__main__":
    app()
