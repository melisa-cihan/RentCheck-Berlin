"""Probe every external data source once and record reachability.

Usage:
    python scripts/probe_sources.py [--label local] [--category portal]

Results are appended to ``data/raw/probes/<label>.jsonl`` and printed as a Markdown table.
Run with ``--label cluster`` from a BHT pod to compare against the home IP.
"""

from __future__ import annotations

from pathlib import Path

import typer
import yaml

from mietcheck.probing import ProbeTarget, format_table, run_probes, save_results
from mietcheck.settings import get_settings

TARGETS_FILE = Path(__file__).with_name("probe_targets.yaml")


def main(label: str = "local", category: str | None = None) -> None:
    """Probe all (or one category of) sources and save the results."""
    settings = get_settings()
    targets = [ProbeTarget.model_validate(t) for t in yaml.safe_load(TARGETS_FILE.read_text())]
    if category:
        targets = [t for t in targets if t.category == category]
    results = run_probes(
        targets,
        user_agent=settings.user_agent,
        timeout_s=settings.http.timeout_s,
        delay_s=settings.http.min_delay_s,
    )
    out = save_results(results, settings.paths.resolve("raw") / "probes", label)
    typer.echo(format_table(results))
    typer.echo(f"\nSaved to {out}")


if __name__ == "__main__":
    typer.run(main)
