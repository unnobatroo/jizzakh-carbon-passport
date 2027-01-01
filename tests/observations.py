"""Small made-up runs for the tests: write a row, read a passport, expect a refusal."""

import re
from contextlib import contextmanager

import psycopg
import pytest

HUAXIN_DISTRICT, AMMC_DISTRICT = "1708225", "1708235"
KILNS = {  # Test amounts, tonnes CO2: process, fuel, electricity
    "Huaxin Cement Jizzakh": (792_900, 629_700, 90_300),
    "Jizzakh Cement Plant (AMMC-built)": (280_200, 216_700, 29_500),
}


def unit(conn, code):
    return conn.execute("SELECT id FROM spatial_units WHERE code = %s", [code]).fetchone()[0]


def new_run(conn, tag="test", ar="AR5"):
    return conn.execute(
        "INSERT INTO inventory_runs (version_tag, gwp_ar_version, boundary_set, methodology_notes) "
        "VALUES (%s, %s, 'test', 'test') RETURNING id",
        [tag, ar],
    ).fetchone()[0]


def observe(
    conn,
    run,
    mass,
    *,
    district=None,
    plant=None,
    scope="scope_1",
    sector="stationary_energy",
    subsector="buildings",
    gas="CO2",
    year=2025,
    month=None,
    u=10,
    tier=1,
    missing=None,
    share=None,
    co2e=None,
    output=None,
):
    low, high = u if isinstance(u, tuple) else (u, u)
    conn.execute(
        "INSERT INTO activity_observations (inventory_run_id, spatial_unit_id, point_source_id, year, month, gpc_sector, "
        "subsector, scope, gas, mass_t, emissions_tco2e, co2e_gwp_ar_version, missing_reason, data_tier, series_method, "
        "uncertainty_low_pct, uncertainty_high_pct, allocation_uncertainty_pct, allocation_method, output_low_pct, output_high_pct, source_ref) VALUES "
        "(%s, %s, (SELECT id FROM point_sources WHERE name = %s), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'measured', "
        "%s, %s, %s, %s, %s, %s, 'test')",
        [
            run,
            district and unit(conn, district),
            plant,
            year,
            month,
            sector,
            subsector,
            scope,
            gas,
            mass,
            co2e and co2e[0],
            co2e and co2e[1],
            missing,
            tier,
            low,
            high,
            share,
            share and "test",
            *(output if isinstance(output, tuple) else (output, output)),
        ],
    )


def add_kilns(conn, run):
    for name, (process, fuel, power) in KILNS.items():
        observe(conn, run, process, plant=name, sector="ippu", subsector="cement_process", u=7, tier=2)
        observe(conn, run, fuel, plant=name, subsector="cement_fuel", u=10, tier=2)
        observe(conn, run, power, plant=name, subsector="cement_power", scope="scope_2", u=15, tier=2)


def passport(conn, run, code, year=2025, table="passport_values"):
    cur = conn.cursor(row_factory=psycopg.rows.dict_row)
    return cur.execute(
        f"SELECT * FROM {table} WHERE inventory_run_id = %s AND spatial_unit_id = %s AND year = %s",
        [run, unit(conn, code), year],
    ).fetchone()


@contextmanager
def refused(conn, message):
    """The statement inside must fail with this message, leaving the transaction usable."""
    with pytest.raises(psycopg.Error, match=re.escape(message)), conn.transaction():
        yield
