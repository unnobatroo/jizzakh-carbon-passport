"""District polygons from HDX (OCHA/FAO). A placeholder until the cadastre supplies official ones."""

import io
import json
import zipfile

import psycopg

from etl import siat, snapshots

FILE = "hdx_boundaries.zip"
URL = (
    "https://data.humdata.org/dataset/66f56d39-3f19-4798-a0df-a0ed9a4836ea/resource/"
    "8fc993bd-bf93-41cc-a9bf-032cd0c2aa83/download/uzb_admin_boundaries.geojson.zip"
)
BOUNDARY_SET = "hdx_cod_ab_2026"
SOATO_FIX = {"132766": "1708237"}  # HDX ids are "UZ" plus the last five SOATO digits, except Yangiobod's


def refresh() -> None:
    snapshots.download(FILE, URL, "CC BY-IGO (OCHA, FAO)")


def polygons() -> dict[str, dict]:
    """GeoJSON geometry of each Jizzakh district by SOATO code."""
    with zipfile.ZipFile(io.BytesIO(snapshots.read(FILE))) as z:
        features = json.loads(z.read("uzb_admin2.geojson"))["features"]
    found = {
        SOATO_FIX.get(i := f["properties"]["adm2_srcid"], "17" + i.removeprefix("UZ")): f["geometry"]
        for f in features
        if f["properties"]["adm1_name"] == "Dzhizak"
    }
    if len(found) != 13:
        raise ValueError(f"expected 13 districts, HDX gave {len(found)}")
    return found


def load(conn: psycopg.Connection, snapshot_id: int) -> None:
    """HDX gives today's boundaries, so the whole series uses them. Areas come from official statistics."""
    area = siat.load("area")
    for code, geometry in polygons().items():
        conn.execute(
            "INSERT INTO spatial_unit_versions (spatial_unit_id, boundary_set, valid_from, geom, official_area_ha, snapshot_id) "
            "SELECT id, %s, '2010-01-01', ST_Multi(ST_GeomFromGeoJSON(%s)), %s, %s FROM spatial_units u WHERE code = %s AND NOT EXISTS "
            "(SELECT FROM spatial_unit_versions v WHERE v.spatial_unit_id = u.id AND v.boundary_set = %s)",
            [
                BOUNDARY_SET,
                json.dumps(geometry),
                siat.held(area.districts[code])(2026) * 100_000,
                snapshot_id,
                code,
                BOUNDARY_SET,
            ],
        )
    conn.execute(
        "INSERT INTO spatial_unit_versions (spatial_unit_id, boundary_set, valid_from, geom, official_area_ha, snapshot_id) "
        "SELECT p.id, %(set)s, '2010-01-01', ST_Multi(ST_Union(v.geom)), %(area)s, %(snapshot)s "
        "FROM spatial_units p JOIN spatial_units d ON d.parent_id = p.id JOIN spatial_unit_versions v ON v.spatial_unit_id = d.id "
        "WHERE p.code = %(region)s AND v.boundary_set = %(set)s AND NOT EXISTS "
        "(SELECT FROM spatial_unit_versions x WHERE x.spatial_unit_id = p.id AND x.boundary_set = %(set)s) GROUP BY p.id",
        {
            "set": BOUNDARY_SET,
            "area": siat.held(area.region)(2026) * 100_000,
            "snapshot": snapshot_id,
            "region": siat.REGION,
        },
    )
