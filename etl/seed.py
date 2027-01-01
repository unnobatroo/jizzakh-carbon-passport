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


def database_url() -> str:
    return os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)


# The specification's English names. SIAT spells these differently (Farish, Zafarabad); the crosswalk file keeps its spelling.
NAMES = {
    "1708201": "Arnasoy",
    "1708204": "Bakhmal",
    "1708209": "Gallaorol",
    "1708212": "Sharof Rashidov",
    "1708215": "Dustlik",
    "1708218": "Zomin",
    "1708220": "Zarbdor",
    "1708223": "Mirzachul",
    "1708225": "Zafarobod",
    "1708228": "Pakhtakor",
    "1708235": "Forish",
    "1708237": "Yangiobod",
    "1708401": "Jizzakh city",
}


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


# The components of a run follow a plant's district of today, its published totals do not.
PUBLISHED_PLANTS = """
    SELECT DISTINCT p.name, d.district_id FROM point_sources p JOIN point_source_districts d ON d.point_source_id = p.id
    JOIN activity_observations o ON o.point_source_id = p.id JOIN inventory_runs r ON r.id = o.inventory_run_id WHERE r.is_published"""


def seed(conn: psycopg.Connection) -> None:
    _insert_constant(conn, "gwp_values", ["gwp_ar_version", "gas"], _read("db/seeds/gwp_values.csv"))
    _insert_constant(
        conn,
        "emission_factors",
        ["activity_type", "gas", "valid_from", "version"],
        _read("db/seeds/emission_factors.csv"),
    )
    _seed_districts(conn)
    _seed_point_sources(conn)


def _seed_districts(conn: psycopg.Connection) -> None:
    conn.execute(
        "INSERT INTO spatial_units (unit_type, code, name_en, name_uz, name_ru) VALUES ('region', %s, 'Jizzakh Region', "
        "'Jizzax viloyati', 'Джизакская область') ON CONFLICT DO NOTHING",
        [REGION],
    )
    for row in _read("discovery/results/crosswalk.csv"):
        code = row["soato"]
        conn.execute(
            "INSERT INTO spatial_units (unit_type, code, name_en, name_uz, name_ru, parent_id) SELECT 'district', %s, %s, %s, "
            "%s, id FROM spatial_units WHERE unit_type = 'region' AND code = %s ON CONFLICT DO NOTHING",
            [code, NAMES[code], row["name_uz_latin"], row["name_ru"], REGION],
        )
        gadm, _, note = row["gadm_id_climate_trace"].partition(" ")
        for scheme, external_id, remark in (
            ("hdx_pcode", row["hdx_pcode"], None),
            ("gadm", gadm, note.strip("()") or None),
        ):
            conn.execute(
                "INSERT INTO admin_crosswalk SELECT id, %s, %s, %s FROM spatial_units WHERE unit_type = 'district' AND code = %s "
                "ON CONFLICT DO NOTHING",
                [scheme, external_id, remark, code],
            )


UPSERT_POINT_SOURCE = """
INSERT INTO point_sources (name, sector, subsector, reporting_district_id, assignment_basis, geom, legal_name, stir, ifut,
                           legal_district_id, eia_category, commissioning_year, external_ids, source_ref)
SELECT %(name)s, %(sector)s, %(kind)s, id, %(basis)s, ST_SetSRID(ST_MakePoint(%(lon)s, %(lat)s), 4326), %(legal_name)s,
       %(stir)s, %(ifut)s, (SELECT id FROM spatial_units WHERE unit_type = 'district' AND code = %(legal_district)s),
       %(eia_category)s, %(commissioning_year)s, coalesce(%(external_ids)s::jsonb, '{}'), %(source_ref)s
FROM spatial_units WHERE unit_type = 'district' AND code = %(district)s
ON CONFLICT (name) DO UPDATE SET
    (sector, subsector, reporting_district_id, assignment_basis, geom, legal_name, stir, ifut, legal_district_id,
     eia_category, commissioning_year, external_ids, source_ref) =
    (EXCLUDED.sector, EXCLUDED.subsector, EXCLUDED.reporting_district_id, EXCLUDED.assignment_basis, EXCLUDED.geom,
     EXCLUDED.legal_name, EXCLUDED.stir, EXCLUDED.ifut, EXCLUDED.legal_district_id, EXCLUDED.eia_category,
     EXCLUDED.commissioning_year, EXCLUDED.external_ids, EXCLUDED.source_ref)
"""


def _seed_point_sources(conn: psycopg.Connection) -> None:
    """An edited row replaces the loaded one: a plant's district may be corrected, until a published run rests on it.

    `kind` says what a site is. Sites without a figure carry the reason in every run: see SITES in etl/run_notes.py.
    """
    published = set(conn.execute(PUBLISHED_PLANTS))
    for row in _read("db/seeds/point_sources.csv"):
        if not conn.execute(UPSERT_POINT_SOURCE, row).rowcount:
            raise ValueError(f"{row['name']}: no district with code {row['district']}")
    if moved := published - set(conn.execute(PUBLISHED_PLANTS)):
        names = ", ".join(sorted(name for name, _ in moved))
        raise ValueError(f"{names}: a published run counts it in its old district, whose totals are frozen")


def load_factors(conn: psycopg.Connection, year: int) -> dict[tuple[str, str | None], dict]:
    """The factors that apply to a year, keyed by (activity_type, gas). The highest version wins."""
    rows = conn.cursor(row_factory=dict_row).execute(
        "SELECT DISTINCT ON (activity_type, gas) * FROM emission_factors "
        "WHERE valid_from <= %(y)s AND coalesce(valid_to, %(y)s) >= %(y)s "
        "ORDER BY activity_type, gas, version DESC, valid_from DESC",
        {"y": year},
    )
    return {(r["activity_type"], r["gas"]): r for r in rows}


if __name__ == "__main__":
    with psycopg.connect(database_url()) as connection:
        seed(connection)
