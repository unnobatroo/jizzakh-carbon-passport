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

GEM = "Global Energy Monitor wiki (start year)"
CLIMATE_TRACE = "Climate TRACE v5.14.0 (position)"
PLANTS = [
    # name, district, basis, lon, lat, start year, external ids, source
    ("Huaxin Cement Jizzakh", "1708225", "registered_address", 67.68694, 40.30672, 2020,
     {"climate_trace": 42547279}, f"{GEM}; {CLIMATE_TRACE}; district from its impact assessment"),
    # The specification says Zafarobod. Every boundary set tested says Forish, and the Center has yet to confirm.
    ("Jizzakh Cement (AMMC-built)", "1708235", "map_position", 67.59482, 40.35020, 2014,
     {"climate_trace": 42547314}, f"{GEM}; {CLIMATE_TRACE}"),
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
    factors = [{"version": 1, **row} for row in _read("db/seeds/emission_factors.csv")]
    _insert_constant(conn, "emission_factors", ["activity_type", "gas", "valid_from", "version"], factors)

    conn.execute(
        "INSERT INTO spatial_units (unit_type, code, name_en, name_uz) VALUES ('region', %s, 'Jizzakh Region', "
        "'Jizzax viloyati') ON CONFLICT DO NOTHING", [REGION])
    for row in _read("discovery/results/crosswalk.csv"):
        conn.execute(
            "INSERT INTO spatial_units (unit_type, code, name_en, name_uz, parent_id) SELECT 'district', %s, %s, %s, id "
            "FROM spatial_units WHERE unit_type = 'region' AND code = %s ON CONFLICT DO NOTHING",
            [row["soato"], row["name_en_siat"], row["name_uz_latin"], REGION])
    for name, district, basis, lon, lat, start, ids, source in PLANTS:
        conn.execute(
            "INSERT INTO point_sources (name, sector, subsector, reporting_district_id, assignment_basis, geom, "
            "commissioning_year, external_ids, source_ref) SELECT %s, 'ippu', 'cement', id, %s, "
            "ST_SetSRID(ST_MakePoint(%s, %s), 4326), %s, %s, %s FROM spatial_units "
            "WHERE unit_type = 'district' AND code = %s ON CONFLICT DO NOTHING",
            [name, basis, lon, lat, start, json.dumps(ids), source, district])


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
