"""What the database refuses, and where it counts a plant."""

import pytest

from tests.observations import add_kilns, new_run, observe, passport, refused, unit

# --- invariant 1: region = sum of districts, plants once, Scope 2 apart


def test_region_is_the_sum_of_districts_and_counts_plants_once(conn):
    run = new_run(conn)
    add_kilns(conn, run)
    observe(conn, run, 45_000, district="1708225")
    observe(conn, run, 80_000, district="1708218")
    observe(conn, run, 999_999, district="1708")  # a regional control total must not enter

    region = passport(conn, run, "1708")
    codes = [r[0] for r in conn.execute("SELECT code FROM spatial_units WHERE unit_type = 'district'")]
    districts = [p for p in (passport(conn, run, c) for c in codes) if p]
    assert len(codes) == 13
    assert region["gross_scope1_tco2e"] == pytest.approx(1_919_500 + 125_000)
    assert region["gross_scope1_tco2e"] == pytest.approx(sum(p["gross_scope1_tco2e"] or 0 for p in districts))
    assert region["gross_scope2_tco2e"] == pytest.approx(119_800)
    assert passport(conn, run, "1708225")["gross_scope1_tco2e"] == pytest.approx(792_900 + 629_700 + 45_000)
    assert passport(conn, run, "1708235")["gross_scope1_tco2e"] == pytest.approx(280_200 + 216_700)
    assert len([e for e in region["exclusions_json"] if "no data" in e["reason"]]) == 10


# --- invariant 2: cropland


def test_cropland_cannot_carry_a_co2_flux(conn):
    run = new_run(conn)
    crop = {"district": "1708225", "scope": "lulucf", "sector": "afolu", "subsector": "annual_cropland"}
    with refused(conn, "cropland_is_neutral"):
        observe(conn, run, -50_000, **crop)
    observe(conn, run, 0, **crop)
    assert passport(conn, run, "1708225")["lulucf_net_flux_tco2e"] == 0


# --- invariant 3: commissioning


def test_plant_cannot_emit_before_it_opened(conn):
    run = new_run(conn)
    with refused(conn, "was not operating in 2019"):
        observe(conn, run, 1, plant="Huaxin Cement Jizzakh", year=2019)
    observe(conn, run, 0, plant="Huaxin Cement Jizzakh", year=2019)
    observe(conn, run, 1, plant="Huaxin Cement Jizzakh", year=2020)


# --- where a plant counts


def test_emissions_follow_the_stack_not_the_office(conn):
    """The recorded district holds until a cadastre polygon contains the stack. The legal address never counts."""
    run = new_run(conn)
    observe(conn, run, 100, plant="Huaxin Cement Jizzakh")
    conn.execute(
        "UPDATE point_sources SET legal_district_id = %s WHERE name = 'Huaxin Cement Jizzakh'", [unit(conn, "1708401")]
    )
    assert passport(conn, run, "1708225")["gross_scope1_tco2e"] == 100
    around = "ST_Multi(ST_MakeEnvelope(67.65, 40.25, 67.75, 40.35, 4326))"
    add = (
        "INSERT INTO spatial_unit_versions (spatial_unit_id, boundary_set, is_cadastral, valid_from, geom) "
        f"VALUES (%s, %s, %s, '2015-01-01', {around})"
    )
    conn.execute(add, [unit(conn, "1708235"), "osm", False])
    assert passport(conn, run, "1708225")["gross_scope1_tco2e"] == 100
    conn.execute(add, [unit(conn, "1708235"), "cadastre", True])
    assert passport(conn, run, "1708225") is None
    assert passport(conn, run, "1708235")["gross_scope1_tco2e"] == 100


def test_names_and_codes_of_other_sources_are_linked(conn):
    assert conn.execute(
        "SELECT count(*), count(name_ru) FROM spatial_units WHERE unit_type = 'district'"
    ).fetchone() == (13, 13)
    assert conn.execute("SELECT count(*) FROM admin_crosswalk").fetchone()[0] == 26
    code = "SELECT u.code FROM admin_crosswalk c JOIN spatial_units u ON u.id = spatial_unit_id WHERE external_id = 'UZB.4.10_1'"
    assert conn.execute(code).fetchone()[0] == "1708225"


# --- double counting and history


def test_a_row_is_an_area_or_a_plant_never_both(conn):
    run = new_run(conn)
    with refused(conn, "area_or_point"):
        observe(conn, run, 1, district="1708225", plant="Huaxin Cement Jizzakh")
    with refused(conn, "area_or_point"):
        observe(conn, run, 1)


def test_months_and_years_do_not_mix_and_rows_do_not_repeat(conn):
    run = new_run(conn)
    observe(conn, run, 1, district="1708225", month=1)
    observe(conn, run, 1, district="1708225", month=2)
    with refused(conn, "annual and monthly"):
        observe(conn, run, 12, district="1708225")
    with refused(conn, "duplicate key"):
        observe(conn, run, 1, district="1708225", month=2)


def test_tree_loss_needs_evidence(conn):
    run = new_run(conn)
    with refused(conn, "loss_needs_evidence"):
        conn.execute(
            "INSERT INTO land_cover_metrics (inventory_run_id, spatial_unit_id, year, tree_to_non_tree_loss_ha, "
            "source_ref) VALUES (%s, %s, 2021, 4126, 'annual map')",
            [run, unit(conn, "1708218")],
        )


def test_publishing_freezes_the_run(conn):
    run = new_run(conn)
    observe(conn, run, 100, district="1708218")
    with refused(conn, "only change from draft"):
        conn.execute("UPDATE inventory_runs SET methodology_notes = 'x' WHERE id = %s", [run])
    conn.execute("UPDATE inventory_runs SET is_published = true WHERE id = %s", [run])
    assert passport(conn, run, "1708218", table="carbon_passports")["gross_scope1_tco2e"] == 100
    with refused(conn, "is published"):
        observe(conn, run, 1, district="1708225")
    with refused(conn, "only change from draft"):
        conn.execute("UPDATE inventory_runs SET is_published = false WHERE id = %s", [run])
    for table in ("activity_observations", "carbon_passports", "emission_factors"):
        with refused(conn, "append-only"):
            conn.execute(f"DELETE FROM {table}")
        with refused(conn, "append-only"):
            conn.execute(f"TRUNCATE {table} CASCADE")
