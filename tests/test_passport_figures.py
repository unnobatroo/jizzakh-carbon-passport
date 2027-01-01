"""How the database view adds up a passport: ranges, tiers, missing figures, warming potentials."""

from math import hypot

import pytest

from etl.cement import HUAXIN, JIZZAX
from tests.observations import new_run, observe, passport, refused, unit

SQUARE = "ST_Multi(ST_MakeEnvelope(67.5, 40.2, 67.6, 40.3, 4326))"


def test_net_uncertainty_and_tiers(conn):
    run = new_run(conn)
    observe(conn, run, 1000, district="1708218", u=10, tier=2)
    observe(conn, run, 500, district="1708218", subsector="industry", u=20, tier=1)
    observe(conn, run, -300, district="1708218", scope="lulucf", sector="afolu", subsector="forest", u=50)
    p = passport(conn, run, "1708218")
    assert p["net_territorial_tco2e"] == pytest.approx(1200)
    assert p["scope1_high_tco2e"] == pytest.approx(1500 + hypot(100, 100))
    assert p["uncertainty_high_tco2e"] == pytest.approx(1200 + hypot(100, 100, 150))
    assert p["removals_share_of_gross_pct"] == pytest.approx(20)
    assert p["tier_breakdown_json"] == {"1": 44.4, "2": 55.6}


def test_same_subsector_adds_linearly_across_districts(conn):
    run = new_run(conn)
    observe(conn, run, 100, district="1708218", u=10)
    observe(conn, run, 100, district="1708225", u=10)
    assert passport(conn, run, "1708")["scope1_high_tco2e"] == pytest.approx(220)


def test_a_plants_rows_share_its_output_range_and_other_plants_do_not(conn):
    run = new_run(conn)
    for plant in (HUAXIN, JIZZAX):
        observe(conn, run, 100, plant=plant, sector="ippu", subsector="cement_process", u=50, output=40)
        observe(conn, run, 200, plant=plant, subsector="cement_fuel", u=50, output=40)
    own = 0.3  # 30% of each row is its own, 40% is the plant's output: 50% together
    assert passport(conn, run, "1708225")["scope1_high_tco2e"] == pytest.approx(
        300 + hypot(100 * own, 200 * own, 300 * 0.4)
    )
    assert passport(conn, run, "1708")["scope1_low_tco2e"] == pytest.approx(
        600 - hypot(200 * own, 400 * own, 300 * 0.4, 300 * 0.4)
    )
    with refused(conn, "output_range_is_a_plants"):
        observe(conn, run, 100, district="1708218", u=50, output=40)
    with refused(conn, "output_range_is_part_of_the_range"):
        observe(conn, run, 100, plant=HUAXIN, u=30, output=40)
    observe(conn, run, 100, plant=HUAXIN, year=2024, u=50, output=(40, 0))
    assert passport(conn, run, "1708225", 2024)["scope1_low_tco2e"] == pytest.approx(50)


def test_net_range_is_in_tonnes_even_when_net_is_near_zero(conn):
    run = new_run(conn)
    observe(conn, run, 1000, district="1708218", u=10)
    observe(conn, run, -999, district="1708218", scope="lulucf", sector="afolu", subsector="forest", u=50)
    p = passport(conn, run, "1708218")
    assert p["net_territorial_tco2e"] == pytest.approx(1)
    assert p["uncertainty_high_tco2e"] - 1 == pytest.approx(hypot(100, 499.5))
    assert 1 - p["uncertainty_low_tco2e"] == pytest.approx(hypot(100, 499.5))


def test_skewed_ranges_never_go_below_zero(conn):
    run = new_run(conn)
    observe(conn, run, 100, district="1708218", sector="afolu", subsector="soils", gas="N2O", u=(70, 200), share=90)
    p = passport(conn, run, "1708218")
    assert p["scope1_low_tco2e"] == 0
    assert p["scope1_high_tco2e"] == pytest.approx(26_500 * (1 + hypot(2, 0.9)))
    with refused(conn, "only_land_use_removes"):
        observe(conn, run, 100, district="1708218", u=(165, 165))
    with refused(conn, "uncertainty_low_pct"):
        conn.execute(
            "INSERT INTO emission_factors (sector, activity_type, value, unit, uncertainty_low_pct, uncertainty_high_pct, "
            "is_placeholder_default, source_ref, valid_from) VALUES ('x', 'x', 1, 'x', 103, 103, true, 'x', 2000)"
        )


def test_sharing_error_cancels_in_the_region(conn):
    run = new_run(conn)
    observe(conn, run, 100, district="1708218", u=10, share=40)
    observe(conn, run, 300, district="1708225", u=10, share=40)
    assert passport(conn, run, "1708218")["scope1_high_tco2e"] == pytest.approx(100 + hypot(10, 40))
    assert passport(conn, run, "1708")["scope1_high_tco2e"] == pytest.approx(440)


def test_missing_stays_missing(conn):
    run = new_run(conn)
    observe(conn, run, 100, district="1708218")
    observe(
        conn,
        run,
        None,
        district="1708218",
        scope="lulucf",
        sector="afolu",
        subsector="saxaul",
        u=None,
        missing="no local growth rate",
    )
    p = passport(conn, run, "1708218")
    assert p["lulucf_net_flux_tco2e"] is None and p["net_territorial_tco2e"] is None
    assert p["exclusions_json"][0]["reason"] == "no local growth rate"
    with refused(conn, "one_value_or_a_reason"):
        observe(conn, run, None, district="1708218", subsector="other")


def test_per_person_and_per_area(conn):
    run = new_run(conn)
    observe(conn, run, 50_000, district="1708225")
    conn.execute(
        "INSERT INTO unit_indicators VALUES (%s, %s, 2025, 'population', 'people', 50000, NULL, NULL, 'SIAT')",
        [run, unit(conn, "1708225")],
    )
    conn.execute(
        "INSERT INTO land_cover_metrics (inventory_run_id, spatial_unit_id, year, tree_ha, shrub_ha, grass_ha, "
        "crop_ha, built_ha, water_ha, bare_ha, wetland_ha, biomass_stock_tc, source_ref) "
        "VALUES (%s, %s, 2025, 10, NULL, 0, 45, 20, 0, 20, 5, 630, 'test')",
        [run, unit(conn, "1708225")],
    )
    conn.execute(
        f"INSERT INTO spatial_unit_versions (spatial_unit_id, boundary_set, valid_from, geom, official_area_ha) "
        f"VALUES (%s, 'test', '2018-01-01', {SQUARE}, 52000)",
        [unit(conn, "1708225")],
    )
    p = passport(conn, run, "1708225")
    assert p["tco2e_per_capita"] == pytest.approx(1)
    assert p["tco2e_per_km2"] == pytest.approx(50_000 / 520)
    assert p["vegetation_cover_pct"] == pytest.approx(60)
    assert p["net_territorial_tco2e"] is None  # cover and stock never act as a flux


def test_warming_potentials_follow_the_run(conn):
    for ar, expected in (("AR5", 28), ("AR6", 27)):
        run = new_run(conn, ar, ar)
        observe(conn, run, 1, district="1708218", gas="CH4", sector="afolu", subsector="livestock")
        assert passport(conn, run, "1708218")["gross_scope1_tco2e"] == pytest.approx(expected)
        # Tonnes of gas stay the only stored figure: nothing can drift from mass x potential.
        assert conn.execute(
            "SELECT mass_t, emissions_tco2e FROM activity_observations WHERE inventory_run_id = %s", [run]
        ).fetchone() == (1, None)


def test_co2e_is_accepted_only_from_sources_without_gas_masses(conn):
    run = new_run(conn)
    road = {"district": "1708218", "sector": "transportation", "subsector": "road"}
    with refused(conn, "co2e_only_without_mass"):
        observe(conn, run, 5, co2e=(5, "AR5"), gas="CO2e", **road)
    with refused(conn, "co2e_only_without_mass"):
        observe(conn, run, None, co2e=(5, "AR5"), gas="CH4", **road)
    with refused(conn, "load the gases separately"):
        observe(conn, run, None, co2e=(5, "AR6"), gas="CO2e", **road)
    observe(conn, run, None, co2e=(500, "AR5"), gas="CO2e", **road)
    assert passport(conn, run, "1708218")["gross_scope1_tco2e"] == 500
    with refused(conn, "a CO2e total and separate gases"):
        observe(conn, run, 5, gas="CO2", **road)
