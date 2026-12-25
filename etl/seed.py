"""Load the reference data: `python -m etl.seed` after `alembic upgrade head`. Safe to run again."""

import csv
import json
import os
from pathlib import Path

import psycopg
from psycopg.rows import dict_row

ROOT = Path(__file__).parents[1]
DEFAULT_DATABASE_URL = "postgresql://jcp:jcp@localhost:5433/jcp"
REGION = "1708"

# The specification's English names. SIAT spells these differently (Farish, Zafarabad); the crosswalk file keeps its spelling.
NAMES = {
    "1708201": "Arnasoy", "1708204": "Bakhmal", "1708209": "Gallaorol", "1708212": "Sharof Rashidov", "1708215": "Dustlik",
    "1708218": "Zomin", "1708220": "Zarbdor", "1708223": "Mirzachul", "1708225": "Zafarobod", "1708228": "Pakhtakor",
    "1708235": "Forish", "1708237": "Yangiobod", "1708401": "Jizzakh city",
}

GEM = "Global Energy Monitor wiki (start year, exact position)"
CLIMATE_TRACE = "Climate TRACE v5.14.0 (asset id)"
PLANTS = [
    # name, physical district, basis, lon, lat, legal name, taxpayer number, activity code, start year, external ids, source.
    # Both are Category 1 (Resolution 234, Annex 1, item 41) and both have their office in Zafarobod.
    # Boundary maps disagree about Huaxin (Zafarobod or Forish). Its own impact assessment gives the site as Zafarobod.
    ("Huaxin Cement Jizzakh", "1708225", "site_address", 67.690016, 40.305860, "Huaxin Cement Jizzakh LLC", None, None, 2020,
     {"climate_trace": 42547279}, f"{GEM}; {CLIMATE_TRACE}; district from its impact assessment"),
    # Its office is in Zafarobod, as the specification says, but its position is in Forish on every boundary set tested.
    # The Center has yet to confirm.
    ("Jizzakh Cement Plant (AMMC-built)", "1708235", "map_position", 67.594571, 40.350577, "JIZZAKH CEMENT PLANT LLC", "309789522",
     "23510", 2014, {"climate_trace": 42547314}, f"{GEM}; {CLIMATE_TRACE}; legal details: orginfo.uz"),
]


def _read(path: str) -> list[dict]:
    with open(ROOT / path, encoding="utf-8", newline="") as f:
        return [{k: v or None for k, v in row.items()} for row in csv.DictReader(f)]


def _insert_constant(conn: psycopg.Connection, table: str, key: list[str], rows: list[dict]) -> None:
    """Insert new rows. An edited row that is already loaded is an error, because these tables never change."""
    columns = list(rows[0])
    match = " AND ".join(f"t.{c} IS NOT DISTINCT FROM i.{c}" for c in columns if c not in key)
    for row in rows:
        names, slots = ", ".join(columns), ", ".join(f"%({c})s" for c in columns)
        if conn.execute(f"INSERT INTO {table} ({names}) VALUES ({slots}) ON CONFLICT DO NOTHING", row).rowcount:
            continue
        same_key = " AND ".join(f"t.{c} IS NOT DISTINCT FROM i.{c}" for c in key)
        found = conn.execute(
            f"SELECT {match} FROM {table} t, (SELECT (jsonb_populate_record(NULL::{table}, %s)).*) i WHERE {same_key}",
            [json.dumps(row)],
        ).fetchone()
        if not found or not found[0]:
            raise ValueError(f"{table} already holds a different row for {row}: add a new version instead")


def seed(conn: psycopg.Connection) -> None:
    _insert_constant(conn, "gwp_values", ["gwp_ar_version", "gas"], _read("db/seeds/gwp_values.csv"))
    _insert_constant(conn, "emission_factors", ["activity_type", "gas", "valid_from", "version"],
                     _read("db/seeds/emission_factors.csv"))

    conn.execute(
        "INSERT INTO spatial_units (unit_type, code, name_en, name_uz, name_ru) VALUES ('region', %s, 'Jizzakh Region', "
        "'Jizzax viloyati', 'Джизакская область') ON CONFLICT DO NOTHING", [REGION])
    for row in _read("discovery/results/crosswalk.csv"):
        conn.execute(
            "INSERT INTO spatial_units (unit_type, code, name_en, name_uz, name_ru, parent_id) SELECT 'district', %s, %s, %s, "
            "%s, id FROM spatial_units WHERE unit_type = 'region' AND code = %s ON CONFLICT DO NOTHING",
            [row["soato"], NAMES[row["soato"]], row["name_uz_latin"], row["name_ru"], REGION])
        gadm, _, note = row["gadm_id_climate_trace"].partition(" ")
        for scheme, external_id, remark in (("hdx_pcode", row["hdx_pcode"], None), ("gadm", gadm, note.strip("()") or None)):
            conn.execute(
                "INSERT INTO admin_crosswalk SELECT id, %s, %s, %s FROM spatial_units WHERE unit_type = 'district' AND code = %s "
                "ON CONFLICT DO NOTHING", [scheme, external_id, remark, row["soato"]])
    for name, district, basis, lon, lat, legal, stir, ifut, start, ids, source in PLANTS:
        conn.execute(
            "INSERT INTO point_sources (name, sector, subsector, reporting_district_id, assignment_basis, geom, legal_name, stir, ifut, "
            "legal_district_id, eia_category, commissioning_year, external_ids, source_ref) SELECT %s, 'ippu', 'cement', id, %s, "
            "ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s, %s, (SELECT id FROM spatial_units WHERE code = '1708225'), 1, %s, %s, %s "
            "FROM spatial_units "
            "WHERE unit_type = 'district' AND code = %s ON CONFLICT DO NOTHING",
            [name, basis, lon, lat, legal, stir, ifut, start, json.dumps(ids), source, district])


def load_factors(conn: psycopg.Connection, year: int) -> dict[tuple[str, str | None], dict]:
    """The factors that apply to a year, keyed by (activity_type, gas). The highest version wins."""
    rows = conn.cursor(row_factory=dict_row).execute(
        "SELECT DISTINCT ON (activity_type, gas) * FROM emission_factors "
        "WHERE valid_from <= %(y)s AND coalesce(valid_to, %(y)s) >= %(y)s "
        "ORDER BY activity_type, gas, version DESC, valid_from DESC", {"y": year})
    return {(r["activity_type"], r["gas"]): r for r in rows}


if __name__ == "__main__":
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)) as connection:
        seed(connection)
