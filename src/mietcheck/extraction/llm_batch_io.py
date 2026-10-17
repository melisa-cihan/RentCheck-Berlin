"""File exchange with the GPU batch job (``scripts/llm_batch.py``)."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Iterable
from pathlib import Path

from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.llm_schema import SYSTEM_PROMPT, json_schema, user_prompt
from mietcheck.processing.normalize import NormalizedListing

BATCH_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "llm_batch.py"
MIN_DESCRIPTION_CHARS = 80  # titles alone are too thin for feature extraction


def listing_key(portal: str, listing_id: str) -> str:
    """Key used in request and answer files."""
    return f"{portal}:{listing_id}"


def text_hash(title: str | None, description: str | None) -> str:
    """Fingerprint of the text an answer was produced from."""
    return hashlib.sha1(f"{title or ''}\n{description or ''}".encode()).hexdigest()[:12]


def _answer_records(directory: Path) -> dict[str, dict[str, str]]:
    path = directory / "answers.jsonl"
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return {r["key"]: r for r in map(json.loads, fh)}  # later answers win


def read_answers(directory: Path) -> dict[tuple[str, str], str]:
    """Answers written by the batch job, keyed by (portal, listing_id)."""
    answers: dict[tuple[str, str], str] = {}
    for key, record in _answer_records(directory).items():
        portal, listing_id = key.split(":", 1)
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
    """Queue listings with a description that have no answer for their current text.

    Returns how many requests were added or refreshed. Open requests of listings that are not
    in ``listings`` are kept, so an export from an older database never removes queued work.
    """
    directory.mkdir(parents=True, exist_ok=True)
    answered = {k: r.get("text_hash") for k, r in _answer_records(directory).items()}
    path = directory / "requests.jsonl"
    requests = _read_requests(path)
    changed = 0
    for listing in listings:
        if len((listing.description or "").strip()) < MIN_DESCRIPTION_CHARS:
            continue
        key = listing_key(listing.portal, listing.listing_id)
        fingerprint = text_hash(listing.title, listing.description)
        if (
            answered.get(key) == fingerprint
            or requests.get(key, {}).get("text_hash") == fingerprint
        ):
            continue
        requests[key] = {
            "key": key,
            "text_hash": fingerprint,
            "system": SYSTEM_PROMPT,
            "user": user_prompt(listing.title, listing.description, hilfe),
        }
        changed += 1
    open_requests = {k: r for k, r in requests.items() if answered.get(k) != r.get("text_hash")}
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for request in open_requests.values():
            fh.write(json.dumps(request, ensure_ascii=False) + "\n")
    tmp.replace(path)
    (directory / "schema.json").write_text(json.dumps(json_schema(hilfe)), encoding="utf-8")
    shutil.copy(BATCH_SCRIPT, directory / "llm_batch.py")
    return changed
