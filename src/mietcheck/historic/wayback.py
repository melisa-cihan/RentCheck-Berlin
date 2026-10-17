"""Minimal client for the Internet Archive Wayback Machine.

- CDX API (https://archive.org/developers/wayback-cdx-server.html) to enumerate captures.
- ``/web/<timestamp>id_/<url>`` to fetch the archived page exactly as captured
  (``id_`` suppresses the Wayback toolbar and link rewriting).
"""

from __future__ import annotations

import re
from collections.abc import Iterator

from pydantic import BaseModel

from mietcheck.collector.http import PoliteClient

CDX_URL = "https://web.archive.org/cdx/search/cdx"
SNAPSHOT_URL = "https://web.archive.org/web/{timestamp}id_/{url}"
CDX_FIELDS = ("timestamp", "original", "digest", "length")
CDX_PAGE_SIZE = 5000
META_CHARSET = re.compile(rb"""<meta[^>]+charset=["']?([\w-]+)""", re.IGNORECASE)


class Capture(BaseModel):
    """One archived capture."""

    timestamp: str
    original: str
    digest: str
    length: int | None


class WaybackClient:
    """Enumerate and download Wayback captures politely."""

    def __init__(self, client: PoliteClient) -> None:
        self._client = client

    def captures(
        self, url_prefix: str, *, from_year: int | None = None, to_year: int | None = None
    ) -> Iterator[Capture]:
        """Yield distinct (by content digest) HTTP-200 HTML captures under ``url_prefix``."""
        params: dict[str, str | int] = {
            "url": url_prefix,
            "matchType": "prefix",
            "filter": "statuscode:200",
            "collapse": "digest",
            "fl": ",".join(CDX_FIELDS),
            "output": "json",
            "limit": CDX_PAGE_SIZE,
            "showResumeKey": "true",
        }
        if from_year:
            params["from"] = from_year
        if to_year:
            params["to"] = to_year
        while True:
            rows = self._client.get(CDX_URL, params=params).json()
            resume_key = None
            for row in rows[1:]:  # first row is the header
                if not row:
                    continue
                if len(row) == 1:
                    resume_key = row[0]
                    continue
                values = dict(zip(CDX_FIELDS, row, strict=True))
                yield Capture(
                    timestamp=values["timestamp"],
                    original=values["original"],
                    digest=values["digest"],
                    length=int(values["length"]) if values["length"].isdigit() else None,
                )
            if not resume_key:
                return
            params["resumeKey"] = resume_key

    def fetch(self, capture: Capture) -> str:
        """Return the archived HTML of ``capture``."""
        url = SNAPSHOT_URL.format(timestamp=capture.timestamp, url=capture.original)
        return decode_html(self._client.get(url).content)


def decode_html(body: bytes) -> str:
    """Decode archived HTML: ``<meta charset>`` if present, else UTF-8, else ISO-8859-1.

    Older ImmoScout pages (2010-2011) are ISO-8859-1 without a meta declaration.
    """
    match = META_CHARSET.search(body[:4096])
    for encoding in (match.group(1).decode() if match else None, "utf-8"):
        if encoding is None:
            continue
        try:
            return body.decode(encoding)
        except (LookupError, UnicodeDecodeError):
            continue
    return body.decode("latin-1")
