"""Lightweight reachability probes for external data sources.

A probe sends a single GET request and records whether the source answers, how fast,
with which content type, and whether the response looks like a bot block.
"""

from __future__ import annotations

import json
import socket
import time
from collections.abc import Iterable
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

import httpx
from pydantic import BaseModel

BLOCK_MARKERS = (
    "captcha",
    "cf-challenge",
    "ich bin kein roboter",
    "access denied",
    "are you a robot",
    "px-captcha",
    "distil",
)
BLOCK_STATUS_CODES = frozenset({401, 403, 405, 429, 451, 503})
HTTP_ERROR_MIN = 400
SNIPPET_LENGTH = 300


class ProbeTarget(BaseModel):
    """One endpoint to probe."""

    name: str
    url: str
    category: str


class ProbeResult(BaseModel):
    """Outcome of probing one target."""

    name: str
    category: str
    url: str
    probed_at: datetime
    host: str
    status_code: int | None
    elapsed_s: float | None
    content_type: str | None
    bytes: int | None
    blocked: bool
    error: str | None
    snippet: str | None

    @property
    def verdict(self) -> str:
        """Short human-readable status."""
        if self.error:
            return "unreachable"
        if self.blocked:
            return "blocked"
        if self.status_code is not None and self.status_code >= HTTP_ERROR_MIN:
            return "http_error"
        return "ok"


def looks_blocked(status_code: int, body: str) -> bool:
    """Heuristic: does a response look like an anti-bot block rather than content?"""
    if status_code in BLOCK_STATUS_CODES:
        return True
    lowered = body[:20_000].lower()
    return any(marker in lowered for marker in BLOCK_MARKERS)


def probe(client: httpx.Client, target: ProbeTarget) -> ProbeResult:
    """Fetch ``target`` once and classify the response."""
    started = time.monotonic()
    base: dict[str, Any] = {
        "name": target.name,
        "category": target.category,
        "url": target.url,
        "probed_at": datetime.now(UTC),
        "host": socket.gethostname(),
    }
    try:
        response = client.get(target.url)
    except httpx.HTTPError as exc:
        return ProbeResult(
            **base,
            status_code=None,
            elapsed_s=None,
            content_type=None,
            bytes=None,
            blocked=False,
            error=f"{type(exc).__name__}: {exc}",
            snippet=None,
        )
    body = response.text
    return ProbeResult(
        **base,
        status_code=response.status_code,
        elapsed_s=round(time.monotonic() - started, 2),
        content_type=response.headers.get("content-type"),
        bytes=len(response.content),
        blocked=looks_blocked(response.status_code, body),
        error=None,
        snippet=" ".join(body[:SNIPPET_LENGTH].split()),
    )


def run_probes(
    targets: Iterable[ProbeTarget], user_agent: str, timeout_s: float, delay_s: float
) -> list[ProbeResult]:
    """Probe all targets sequentially with a fixed politeness delay."""
    headers = {"User-Agent": user_agent, "Accept-Language": "de-DE,de;q=0.9,en;q=0.5"}
    results: list[ProbeResult] = []
    with httpx.Client(headers=headers, timeout=timeout_s, follow_redirects=True) as client:
        for target in targets:
            results.append(probe(client, target))
            time.sleep(delay_s)
    return results


def save_results(results: list[ProbeResult], out_dir: Path, label: str) -> Path:
    """Append probe results as JSON lines to ``out_dir/<label>.jsonl``."""
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"{label}.jsonl"
    with path.open("a", encoding="utf-8") as fh:
        for result in results:
            fh.write(json.dumps(result.model_dump(mode="json"), ensure_ascii=False) + "\n")
    return path


def format_table(results: list[ProbeResult]) -> str:
    """Render results as a Markdown table for the console and docs."""
    lines = ["| source | verdict | status | s | content-type |", "|---|---|---|---|---|"]
    for r in results:
        ctype = (r.content_type or "").split(";")[0]
        lines.append(
            f"| {r.name} | {r.verdict} | {r.status_code or '-'} | {r.elapsed_s or '-'} | {ctype} |"
        )
    return "\n".join(lines)
