"""Download official reference documents listed in ``data/reference/sources.yaml``.

Files are stored under ``data/raw/reference/<edition>/<kind>.pdf``; their SHA-256 hashes are
written to ``data/reference/checksums.yaml`` so a later download can be verified.
"""

from __future__ import annotations

import hashlib
from pathlib import Path

import structlog
import yaml

from mietcheck.collector.http import PoliteClient

log = structlog.get_logger(__name__)


def download_mietspiegel(
    client: PoliteClient, sources_file: Path, target_dir: Path, checksums_file: Path
) -> dict[str, str]:
    """Download every Mietspiegel document that is not present yet; return all checksums."""
    sources = yaml.safe_load(sources_file.read_text(encoding="utf-8"))["mietspiegel"]
    known: dict[str, str] = (
        yaml.safe_load(checksums_file.read_text(encoding="utf-8")) or {}
        if checksums_file.exists()
        else {}
    )
    for edition, documents in sources.items():
        for kind, url in documents.items():
            key = f"{edition}/{kind}"
            path = target_dir / str(edition) / f"{kind}.pdf"
            if not path.exists():
                path.parent.mkdir(parents=True, exist_ok=True)
                path.write_bytes(client.get(url).content)
                log.info("reference.downloaded", document=key, bytes=path.stat().st_size)
            digest = hashlib.sha256(path.read_bytes()).hexdigest()
            if key in known and known[key] != digest:
                log.warning("reference.checksum_changed", document=key)
            known[key] = digest
    checksums_file.write_text(yaml.safe_dump(known, sort_keys=True), encoding="utf-8")
    return known
