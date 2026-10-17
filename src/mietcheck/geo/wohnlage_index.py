"""Resolve a listing location to Wohnlage, Ost/West region and planning area.

Precision levels, best first:
    address      street + house number found in the official address list
    coordinates  portal coordinates within ``MAX_SNAP_M`` of an official address
    street       street (+ PLZ) known; Wohnlage = set over all addresses of that street
    plz          only the postcode is known
    ortsteil     only the Ortsteil name is known
    none         nothing usable
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd
from scipy.spatial import cKDTree

from mietcheck.domain.models import Region, Wohnlage
from mietcheck.geo.addresses import (
    ParsedAddress,
    locality_candidates,
    normalize_number,
    normalize_place,
    normalize_street,
)

MAX_SNAP_M = 30.0
EARTH_M_PER_DEG_LAT = 111_320.0
BERLIN_LAT = 52.52


@dataclass(frozen=True)
class GeoMatch:
    """Location information derived for one listing."""

    precision: str
    wohnlagen: frozenset[Wohnlage] = field(default_factory=lambda: frozenset(Wohnlage))
    regions: frozenset[Region] = field(default_factory=lambda: frozenset(Region))
    bezirk: str | None = None
    planungsraum: str | None = None
    plr_id: str | None = None
    ortsteil: str | None = None
    plz: str | None = None
    lat: float | None = None
    lon: float | None = None


def _group_rows(frame: pd.DataFrame, keys: list[str]) -> dict[tuple[str, ...], np.ndarray]:
    """Row positions per key tuple (always tuples, also for a single key column)."""
    groups: dict[tuple[str, ...], np.ndarray] = {}
    for key, rows in frame.groupby(keys).indices.items():
        groups[key if isinstance(key, tuple) else (key,)] = np.asarray(rows)
    return groups


def _project(lat: np.ndarray, lon: np.ndarray) -> np.ndarray:
    """Local equirectangular projection to metres (accurate enough within Berlin)."""
    x = lon * EARTH_M_PER_DEG_LAT * np.cos(np.radians(BERLIN_LAT))
    y = lat * EARTH_M_PER_DEG_LAT
    return np.column_stack([x, y])


class WohnlageIndex:
    """In-memory index over the official Wohnlage address list."""

    def __init__(self, addresses: pd.DataFrame) -> None:
        frame = addresses.copy()
        frame["street_key"] = frame["strasse"].map(normalize_street)
        frame["number_key"] = frame["hnr"].astype(str).str.upper()
        self._frame = frame.reset_index(drop=True)
        self._by_address = {
            (s, n, p): i
            for i, (s, n, p) in enumerate(
                zip(frame["street_key"], frame["number_key"], frame["plz"], strict=True)
            )
        }
        self._by_address_any_plz: dict[tuple[str, str], list[int]] = {}
        for i, (s, n) in enumerate(zip(frame["street_key"], frame["number_key"], strict=True)):
            self._by_address_any_plz.setdefault((s, n), []).append(i)
        self._street_groups = _group_rows(frame, ["street_key", "plz"])
        self._street_any_plz = _group_rows(frame, ["street_key"])
        self._plz_groups = _group_rows(frame, ["plz"])
        self._ortsteil_groups = (
            _group_rows(
                frame.assign(place_key=frame["ortsteil"].map(normalize_place)), ["place_key"]
            )
            if "ortsteil" in frame
            else {}
        )
        self._tree = cKDTree(_project(frame["lat"].to_numpy(), frame["lon"].to_numpy()))

    def __len__(self) -> int:
        return len(self._frame)

    def resolve(
        self,
        address: ParsedAddress,
        lat: float | None = None,
        lon: float | None = None,
        raw_text: str | None = None,
    ) -> GeoMatch:
        """Best available match for an address and/or coordinates.

        ``raw_text`` is the unparsed address string, used to find an Ortsteil name.
        """
        street_key = normalize_street(address.street) if address.street else None
        if street_key and address.number:
            row = self._exact(street_key, normalize_number(address.number), address.plz)
            if row is not None:
                return self._single("address", row)
        # Coordinates of listings with a hidden house number are approximate: do not snap
        # them to a single address, fall back to the street-level set instead.
        number_hidden = street_key is not None and not address.number
        if lat is not None and lon is not None and not number_hidden:
            row = self._snap(lat, lon, street_key)
            if row is not None:
                return self._single("coordinates", row)
        if street_key:
            rows = self._street_rows(street_key, address.plz)
            if rows is not None:
                return self._group("street", rows, address.plz)
        if address.plz and (address.plz,) in self._plz_groups:
            return self._group("plz", self._plz_groups[(address.plz,)], address.plz)
        for name in locality_candidates(raw_text or address.locality):
            rows = self._ortsteil_groups.get((normalize_place(name),))
            if rows is not None:
                return self._group("ortsteil", rows, None)
        return GeoMatch(precision="none", plz=address.plz, lat=lat, lon=lon)

    def _exact(self, street: str, number: str, plz: str | None) -> int | None:
        if plz and (street, number, plz) in self._by_address:
            return self._by_address[(street, number, plz)]
        candidates = self._by_address_any_plz.get((street, number), [])
        return candidates[0] if len(candidates) == 1 else None

    def _snap(self, lat: float, lon: float, street_key: str | None) -> int | None:
        point = _project(np.array([lat]), np.array([lon]))[0]
        distance, row = self._tree.query(point)
        if distance > MAX_SNAP_M:
            return None
        if street_key and self._frame.at[int(row), "street_key"] != street_key:
            return None
        return int(row)

    def _street_rows(self, street: str, plz: str | None) -> np.ndarray | None:
        if plz and (street, plz) in self._street_groups:
            return self._street_groups[(street, plz)]
        return self._street_any_plz.get((street,))

    def _single(self, precision: str, row: int) -> GeoMatch:
        record = self._frame.iloc[row]
        return GeoMatch(
            precision=precision,
            wohnlagen=frozenset({Wohnlage(record["wol"])}),
            regions=frozenset({Region(record["stadtteil"])}),
            bezirk=record["bezname"],
            planungsraum=record["plr_name"],
            plr_id=record.get("plr_id"),
            ortsteil=record.get("ortsteil"),
            plz=record["plz"],
            lat=float(record["lat"]),
            lon=float(record["lon"]),
        )

    def _group(self, precision: str, rows: np.ndarray, plz: str | None) -> GeoMatch:
        subset = self._frame.iloc[rows]
        bezirke = subset["bezname"].unique()
        planungsraeume = subset["plr_name"].unique()
        ortsteile: list[str] = list(subset["ortsteil"].unique()) if "ortsteil" in subset else []
        return GeoMatch(
            precision=precision,
            wohnlagen=frozenset(Wohnlage(w) for w in subset["wol"].unique()),
            regions=frozenset(Region(r) for r in subset["stadtteil"].unique()),
            bezirk=bezirke[0] if len(bezirke) == 1 else None,
            planungsraum=planungsraeume[0] if len(planungsraeume) == 1 else None,
            plr_id=subset["plr_id"].iloc[0]
            if len(planungsraeume) == 1 and "plr_id" in subset
            else None,
            ortsteil=ortsteile[0] if len(ortsteile) == 1 else None,
            plz=plz or (subset["plz"].iloc[0] if subset["plz"].nunique() == 1 else None),
            lat=float(subset["lat"].mean()),
            lon=float(subset["lon"].mean()),
        )
