"""File exchange with the GPU batch job (``scripts/llm_batch.py``)."""

from __future__ import annotations

import hashlib
import json
import shutil
from collections.abc import Iterable
from pathlib import Path

from mietcheck.domain.orientierungshilfe import Orientierungshilfe
from mietcheck.extraction.llm_schema import (
    SCOPE_PART,
    SYSTEM_PROMPT,
    extraction_parts,
    json_schema,
    user_prompt,
)
from mietcheck.processing.normalize import NormalizedListing

BATCH_SCRIPT = Path(__file__).resolve().parents[3] / "scripts" / "llm_batch.py"
MIN_DESCRIPTION_CHARS = 80  # titles alone are too thin for feature extraction


PART_SEPARATOR = "#"


def listing_key(portal: str, listing_id: str, part: str | None = None) -> str:
    """Key used in request and answer files (``portal:id#part`` for prompt parts)."""
    key = f"{portal}:{listing_id}"
    return f"{key}{PART_SEPARATOR}{part}" if part else key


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
    """Answers keyed by (portal, listing_id); answers of prompt parts are merged.

    A listing counts as answered only when all of its parts are present.
    """
    merged: dict[tuple[str, str], dict[str, object]] = {}
    parts_seen: dict[tuple[str, str], set[str]] = {}
    expected: set[str] = set()
    for key, record in _answer_records(directory).items():
        listing, _, part = key.partition(PART_SEPARATOR)
        portal, listing_id = listing.split(":", 1)
        try:
            answer = json.loads(record["answer"])
        except json.JSONDecodeError:
            continue
        merged.setdefault((portal, listing_id), {}).update(answer)
        parts_seen.setdefault((portal, listing_id), set()).add(part)
        expected.add(part)
    return {
        key: json.dumps(answer, ensure_ascii=False)
        for key, answer in merged.items()
        if parts_seen[key] >= expected or "" in parts_seen[key]
    }


def _read_requests(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8") as fh:
        return {r["key"]: r for r in map(json.loads, fh)}


def export_requests(
    listings: Iterable[NormalizedListing], hilfe: Orientierungshilfe, directory: Path
) -> int:
    """Queue one request per prompt part for listings with a description.

    Parts already answered for the current text are skipped; open requests of listings not in
    ``listings`` are kept. Returns the number of requests added or refreshed.
    """
    directory.mkdir(parents=True, exist_ok=True)
    parts = extraction_parts(hilfe)
    answered = {k: r.get("text_hash") for k, r in _answer_records(directory).items()}
    path = directory / "requests.jsonl"
    requests = _read_requests(path)
    changed = 0
    for listing in listings:
        if len((listing.description or "").strip()) < MIN_DESCRIPTION_CHARS:
            continue
        for part, fields in parts.items():
            key = listing_key(listing.portal, listing.listing_id, part)
            prompt = user_prompt(
                listing.title, listing.description, fields, with_year=part == SCOPE_PART
            )
            # Fingerprint of the full prompt: a new listing text OR a changed field definition
            # makes the old answer stale, so the listing is extracted again.
            fingerprint = text_hash(SYSTEM_PROMPT, prompt)
            if fingerprint in (answered.get(key), requests.get(key, {}).get("text_hash")):
                continue
            requests[key] = {
                "key": key,
                "text_hash": fingerprint,
                "schema_id": part,
                "system": SYSTEM_PROMPT,
                "user": prompt,
            }
            changed += 1
    # Requests built for a prompt layout that no longer exists cannot be answered: drop them.
    open_requests = {
        k: r
        for k, r in requests.items()
        if answered.get(k) != r.get("text_hash") and r.get("schema_id") in parts
    }
    tmp = path.with_suffix(".tmp")
    with tmp.open("w", encoding="utf-8") as fh:
        for request in open_requests.values():
            fh.write(json.dumps(request, ensure_ascii=False) + "\n")
    tmp.replace(path)
    schemas = {
        part: json_schema(fields, with_year=part == SCOPE_PART) for part, fields in parts.items()
    }
    (directory / "schemas.json").write_text(json.dumps(schemas), encoding="utf-8")
    shutil.copy(BATCH_SCRIPT, directory / "llm_batch.py")
    return changed
