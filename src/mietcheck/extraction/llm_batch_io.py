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


def export_requests(
    listings: Iterable[NormalizedListing], hilfe: Orientierungshilfe, directory: Path
) -> int:
    """Write requests for listings with text and no answer yet; return how many."""
    directory.mkdir(parents=True, exist_ok=True)
    answered = read_answers(directory)
    count = 0
    with (directory / "requests.jsonl").open("w", encoding="utf-8") as fh:
        for listing in listings:
            text = f"{listing.title or ''} {listing.description or ''}"
            if len(text.strip()) < MIN_TEXT_CHARS:
                continue
            if (listing.portal, listing.listing_id) in answered:
                continue
            request = {
                "key": listing_key(listing.portal, listing.listing_id),
                "system": SYSTEM_PROMPT,
                "user": user_prompt(listing.title, listing.description, hilfe),
            }
            fh.write(json.dumps(request, ensure_ascii=False) + "\n")
            count += 1
    (directory / "schema.json").write_text(json.dumps(json_schema(hilfe)), encoding="utf-8")
    shutil.copy(BATCH_SCRIPT, directory / "llm_batch.py")
    return count
