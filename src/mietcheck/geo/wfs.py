"""Download point features from a WFS (GDI Berlin) page by page."""

from __future__ import annotations

from collections.abc import Iterator
from typing import Any

import structlog

from mietcheck.collector.http import PoliteClient

log = structlog.get_logger(__name__)
PAGE_SIZE = 25_000


def iter_features(
    client: PoliteClient, service_url: str, type_name: str, srs: str = "EPSG:4326"
) -> Iterator[dict[str, Any]]:
    """Yield ``properties`` plus ``lon``/``lat`` of every feature of ``type_name``."""
    start = 0
    while True:
        response = client.get(
            service_url,
            params={
                "SERVICE": "WFS",
                "VERSION": "2.0.0",
                "REQUEST": "GetFeature",
                "TYPENAMES": type_name,
                "OUTPUTFORMAT": "application/json",
                "SRSNAME": srs,
                "COUNT": PAGE_SIZE,
                "STARTINDEX": start,
                "SORTBY": "schluessel",
            },
        )
        features = response.json().get("features", [])
        for feature in features:
            lon, lat = feature["geometry"]["coordinates"][:2]
            yield {**feature["properties"], "lon": lon, "lat": lat}
        log.info("wfs.page", type_name=type_name, start=start, features=len(features))
        if len(features) < PAGE_SIZE:
            return
        start += PAGE_SIZE
