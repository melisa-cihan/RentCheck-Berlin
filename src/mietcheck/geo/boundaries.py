"""Administrative boundaries (GDI Berlin WFS) and their join onto the address list."""

from __future__ import annotations

from pathlib import Path

import geopandas as gpd
import pandas as pd

from mietcheck.collector.http import PoliteClient

GDI = "https://gdi.berlin.de/services/wfs/{service}"
LAYERS = {
    "ortsteile": ("alkis_ortsteile", "alkis_ortsteile:ortsteile"),
    "bezirke": ("alkis_bezirke", "alkis_bezirke:bezirksgrenzen"),
    "lor_planungsraeume": ("lor_2021", "lor_2021:a_lor_plr_2021"),
    "lor_bezirksregionen": ("lor_2021", "lor_2021:b_lor_bzr_2021"),
}


def download_layer(client: PoliteClient, name: str, target_dir: Path) -> Path:
    """Download one boundary layer as GeoJSON (EPSG:4326)."""
    service, type_name = LAYERS[name]
    response = client.get(
        GDI.format(service=service),
        params={
            "SERVICE": "WFS",
            "VERSION": "2.0.0",
            "REQUEST": "GetFeature",
            "TYPENAMES": type_name,
            "OUTPUTFORMAT": "application/json",
            "SRSNAME": "EPSG:4326",
        },
    )
    target_dir.mkdir(parents=True, exist_ok=True)
    path = target_dir / f"{name}.geojson"
    path.write_bytes(response.content)
    return path


def enrich_addresses(
    addresses: pd.DataFrame, ortsteile: gpd.GeoDataFrame, planungsraeume: gpd.GeoDataFrame
) -> pd.DataFrame:
    """Add ``ortsteil``, ``plr_id``, ``bzr_id``, ``bzr_name`` to every address point."""
    points = gpd.GeoDataFrame(
        addresses,
        geometry=gpd.points_from_xy(addresses["lon"], addresses["lat"]),
        crs="EPSG:4326",
    )
    with_ortsteil = gpd.sjoin(
        points,
        ortsteile[["nam", "geometry"]].rename(columns={"nam": "ortsteil"}),
        how="left",
        predicate="within",
    ).drop(columns="index_right")
    plr = planungsraeume[["plr_id", "bzr_id", "bzr_name", "geometry"]]
    joined = gpd.sjoin(with_ortsteil, plr, how="left", predicate="within").drop(
        columns="index_right"
    )
    joined = joined[~joined.index.duplicated(keep="first")]
    return pd.DataFrame(joined.drop(columns="geometry"))


def ortsteil_bezirk(ortsteile: Path, bezirke: Path) -> dict[str, str]:
    """Ortsteil name -> Bezirk name (the Bezirk that contains the Ortsteil's interior point)."""
    parts = gpd.read_file(ortsteile).to_crs(25833)
    districts = gpd.read_file(bezirke).to_crs(25833)[["namgem", "geometry"]]
    points = parts.set_geometry(parts.geometry.representative_point())
    joined = gpd.sjoin(points, districts, predicate="within", how="left")
    return dict(zip(joined["nam"], joined["namgem"], strict=True))
