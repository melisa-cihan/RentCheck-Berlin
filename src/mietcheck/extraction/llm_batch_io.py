"""File exchange with the GPU batch job (``scripts/llm_batch.py``)."""

from __future__ import annotations

import json
import shutil
from collections.abc import Iterable
from pathlib import Path

from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.llm_schema import SYSTEM_PROMPT, json_schema, user_prompt
from mietcheck.processing.normalize import NormalizedListing

BATCH_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "llm_batch.py"
MIN_TEXT_CHARS = 40


def listing_key(portal: str, listing_id: str) -> str:
    """Key used in request and answer files."""
    return f"{portal}:{listing_id}"


def read_answers(directory: Path) -> dict[tuple[str, str], str]:
    """Answers written by the batch job, keyed by (portal, listing_id)."""
    path = directory / "answers.jsonl"
    if not path.exists():
        return {}
    answers: dict[tuple[str, str], str] = {}
    with path.open(encoding="utf-8") as fh:
        for line in fh:
            record = json.loads(line)
            portal, listing_id = record["key"].split(":", 1)
            answers[(portal, listing_id)] = record["answer"]
    return answers


def _read_requests(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return {r["key"]: r for r in map(json.loads, fh)}


def export_requests(
    listings: Iterable[NormalizedListing], hilfe: Orientierungshilfe, directory: Path
) -> int:
    """Add requests for listings with text and no answer yet; return how many are new.

    Existing open requests are kept, so an export from an older or empty database never
    removes work that is already queued.
    """
    directory.mkdir(parents=True, exist_ok=True)
    answered = {listing_key(*key) for key in read_answers(directory)}
    path = directory / "requests.jsonl"
    requests = {k: r for k, r in _read_requests(path).items() if k not in answered}
    before = len(requests)
    for listing in listings:
        key = listing_key(listing.portal, listing.listing_id)
        text = f"{listing.title or ''} {listing.description or ''}"
        if key in answered or key in requests or len(text.strip()) < MIN_TEXT_CHARS:
            continue
        requests[key] = {
            "key": key,
            "system": SYSTEM_PROMPT,
            "user": user_prompt(listing.title, listing.description, hilfe),
        }
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for request in requests.values():
            fh.write(json.dumps(request, ensure_ascii=False) + "\n")
    tmp.replace(path)
    (directory / "schema.json").write_text(json.dumps(json_schema(hilfe)), encoding="utf-8")
    shutil.copy(BATCH_SCRIPT, directory / "llm_batch.py")
    return len(requests) - before
