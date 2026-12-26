from math import hypot

import psycopg
import pytest

from api import main
from etl.seed import load_factors, seed

SQUARE = "ST_Multi(ST_MakeEnvelope(67.5, 40.2, 67.6, 40.3, 4326))"
KILNS = {  # Test amounts, tonnes CO2: process, fuel, electricity
    "Huaxin Cement Jizzakh": (792_900, 629_700, 90_300),
    "Jizzakh Cement Plant (AMMC-built)": (280_200, 216_700, 29_500),
}


def unit(conn, code):
    return conn.execute("SELECT id FROM spatial_units WHERE code = %s", [code]).fetchone()[0]


def new_run(conn, tag="test", ar="AR5"):
    return conn.execute(
        "INSERT INTO inventory_runs (version_tag, gwp_ar_version, boundary_set, methodology_notes) "
        "VALUES (%s, %s, 'test', 'test') RETURNING id", [tag, ar]).fetchone()[0]


def observe(conn, run, mass, *, district=None, plant=None, scope="scope_1", sector="stationary_energy",
            subsector="buildings", gas="CO2", year=2025, month=None, u=10, tier=1, missing=None, share=None, co2e=None):
    low, high = u if isinstance(u, tuple) else (u, u)
    conn.execute(
        "INSERT INTO activity_observations (inventory_run_id, spatial_unit_id, point_source_id, year, month, gpc_sector, "
        "subsector, scope, gas, mass_t, emissions_tco2e, co2e_gwp_ar_version, missing_reason, data_tier, series_method, "
        "uncertainty_low_pct, uncertainty_high_pct, allocation_uncertainty_pct, allocation_method, source_ref) VALUES "
        "(%s, %s, (SELECT id FROM point_sources WHERE name = %s), %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'measured', "
        "%s, %s, %s, %s, 'test')",
        [run, district and unit(conn, district), plant, year, month, sector, subsector, scope, gas, mass, co2e and co2e[0],
         co2e and co2e[1], missing, tier, low, high, share, share and "test"])


def add_kilns(conn, run):
    for name, (process, fuel, power) in KILNS.items():
        observe(conn, run, process, plant=name, sector="ippu", subsector="cement_process", u=7, tier=2)
        observe(conn, run, fuel, plant=name, subsector="cement_fuel", u=10, tier=2)
        observe(conn, run, power, plant=name, subsector="cement_power", scope="scope_2", u=15, tier=2)


def passport(conn, run, code, year=2025, table="passport_values"):
    cur = conn.cursor(row_factory=psycopg.rows.dict_row)
    return cur.execute(f"SELECT * FROM {table} WHERE inventory_run_id = %s AND spatial_unit_id = %s AND year = %s",
                       [run, unit(conn, code), year]).fetchone()


def refused(conn, message):
    """The statement inside must fail with this message, leaving the transaction usable."""
    class Block:
        def __enter__(self):
            self.savepoint = conn.transaction()
            self.savepoint.__enter__()

        def __exit__(self, kind, error, tb):
            self.savepoint.__exit__(kind, error, tb)
            assert error is not None, f"expected a refusal mentioning '{message}'"
            assert isinstance(error, psycopg.Error) and message in str(error), error
            return True
    return Block()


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


# --- passport figures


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
        conn.execute("INSERT INTO emission_factors (sector, activity_type, value, unit, uncertainty_low_pct, uncertainty_high_pct, "
                     "is_placeholder_default, source_ref, valid_from) VALUES ('x', 'x', 1, 'x', 103, 103, true, 'x', 2000)")


def test_sharing_error_cancels_in_the_region(conn):
    run = new_run(conn)
    observe(conn, run, 100, district="1708218", u=10, share=40)
    observe(conn, run, 300, district="1708225", u=10, share=40)
    assert passport(conn, run, "1708218")["scope1_high_tco2e"] == pytest.approx(100 + hypot(10, 40))
    assert passport(conn, run, "1708")["scope1_high_tco2e"] == pytest.approx(440)


def test_missing_stays_missing(conn):
    run = new_run(conn)
    observe(conn, run, 100, district="1708218")
    observe(conn, run, None, district="1708218", scope="lulucf", sector="afolu", subsector="saxaul", u=None,
            missing="no local growth rate")
    p = passport(conn, run, "1708218")
    assert p["lulucf_net_flux_tco2e"] is None and p["net_territorial_tco2e"] is None
    assert p["exclusions_json"][0]["reason"] == "no local growth rate"
    with refused(conn, "one_value_or_a_reason"):
        observe(conn, run, None, district="1708218", subsector="other")


def test_per_person_and_per_area(conn):
    run = new_run(conn)
    observe(conn, run, 50_000, district="1708225")
    conn.execute("INSERT INTO unit_indicators VALUES (%s, %s, 2025, 'population', 'people', 50000, NULL, NULL, 'SIAT')",
                 [run, unit(conn, "1708225")])
    conn.execute("INSERT INTO land_cover_metrics (inventory_run_id, spatial_unit_id, year, tree_ha, shrub_ha, grass_ha, "
                 "crop_ha, built_ha, water_ha, bare_ha, wetland_ha, biomass_stock_tc, source_ref) "
                 "VALUES (%s, %s, 2025, 10, NULL, 0, 45, 20, 0, 20, 5, 630, 'test')", [run, unit(conn, "1708225")])
    conn.execute(f"INSERT INTO spatial_unit_versions (spatial_unit_id, boundary_set, valid_from, geom, official_area_ha) "
                 f"VALUES (%s, 'test', '2018-01-01', {SQUARE}, 52000)", [unit(conn, "1708225")])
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
        assert conn.execute("SELECT mass_t, emissions_tco2e FROM activity_observations WHERE inventory_run_id = %s",
                            [run]).fetchone() == (1, None)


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


# --- where a plant counts


def test_emissions_follow_the_stack_not_the_office(conn):
    """The recorded district holds until a cadastre polygon contains the stack. The legal address never counts."""
    run = new_run(conn)
    observe(conn, run, 100, plant="Huaxin Cement Jizzakh")
    conn.execute("UPDATE point_sources SET legal_district_id = %s WHERE name = 'Huaxin Cement Jizzakh'", [unit(conn, "1708401")])
    assert passport(conn, run, "1708225")["gross_scope1_tco2e"] == 100
    around = "ST_Multi(ST_MakeEnvelope(67.65, 40.25, 67.75, 40.35, 4326))"
    add = ("INSERT INTO spatial_unit_versions (spatial_unit_id, boundary_set, is_cadastral, valid_from, geom) "
           f"VALUES (%s, %s, %s, '2015-01-01', {around})")
    conn.execute(add, [unit(conn, "1708235"), "osm", False])
    assert passport(conn, run, "1708225")["gross_scope1_tco2e"] == 100
    conn.execute(add, [unit(conn, "1708235"), "cadastre", True])
    assert passport(conn, run, "1708225") is None
    assert passport(conn, run, "1708235")["gross_scope1_tco2e"] == 100


def test_names_and_codes_of_other_sources_are_linked(conn):
    assert conn.execute("SELECT count(*), count(name_ru) FROM spatial_units WHERE unit_type = 'district'").fetchone() == (13, 13)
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
        conn.execute("INSERT INTO land_cover_metrics (inventory_run_id, spatial_unit_id, year, tree_to_non_tree_loss_ha, "
                     "source_ref) VALUES (%s, %s, 2021, 4126, 'annual map')", [run, unit(conn, "1708218")])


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


# --- factors


def test_a_national_factor_replaces_a_placeholder_without_code_changes(conn):
    assert load_factors(conn, 2025)["grid_electricity", "CO2"]["is_placeholder_default"]
    conn.execute("INSERT INTO emission_factors (sector, activity_type, gas, value, unit, is_placeholder_default, source_ref, "
                 "valid_from, version) VALUES ('stationary_energy', 'grid_electricity', 'CO2', 0.5, 't/MWh', false, 'test', 2024, 3)")
    assert load_factors(conn, 2025)["grid_electricity", "CO2"]["value"] == 0.5
    assert load_factors(conn, 2023)["grid_electricity", "CO2"]["value"] == 0.569


def test_factors_reproduce_the_national_inventory(conn):
    """Uzbekistan inventory 1990-2022, year 2022: herds Tables 5.9 and 5.10, forest Tables 6.5 and 6.6."""
    f = load_factors(conn, 2022)
    for animal, thousand_head, published_ggco2e in (
        ("dairy_cattle", 382.40 + 4335.10, 8057.490),
        # The herd table's "other cattle" column is all cattle: only minus the cows does it give the published figure.
        ("other_cattle", 1034.46 + 12664.51 - (382.40 + 4335.10), 11819.601),
        ("sheep", 1925.85 + 17706.70, 2748.557), ("goats", 581.80 + 3072.05, 511.539), ("horses", 15.82 + 248.88, 133.407),
    ):
        assert thousand_head * f[f"enteric_{animal}", "CH4"]["value"] * 28 == pytest.approx(published_ggco2e, rel=1e-3)
    area_kha = {"juniper": 298.60, "other_mountain": 74.73, "poplar": 36.30, "other_valley": 24.68, "saxaul": 2793.9, "shrub": 240.62}
    growth = sum(ha * f[f"forest_growth_{k}", None]["value"] for k, ha in area_kha.items()) * 44 / 12
    # The published net figure is after wood removals, which are small.
    assert growth == pytest.approx(3165.183, rel=0.03)
    assert growth > 3165.183


def test_seeding_twice_is_safe_and_edits_are_caught(conn, monkeypatch):
    before = conn.execute("SELECT count(*) FROM emission_factors").fetchone()
    seed(conn)
    assert conn.execute("SELECT count(*) FROM emission_factors").fetchone() == before
    import etl.seed as module
    original = module._read
    monkeypatch.setattr(module, "_read", lambda p: [r | ({"value": "9"} if "value" in r else {}) for r in original(p)])
    with pytest.raises(ValueError, match="add a new version"):
        seed(conn)


def test_regional_gas_matches_the_discovery_figure(conn, live):
    f = load_factors(conn, 2025)
    tco2 = live["statistics"]["region"]["gas_mcm"]["2025"] * f["natural_gas_heat_content", None]["value"] * f["natural_gas", "CO2"]["value"]
    assert tco2 == pytest.approx(live["statistics"]["region"]["gas_tco2_2025"], rel=1e-6)


def test_a_plant_keeps_the_part_that_is_known(conn):
    run = new_run(conn, "plants")
    name = "Huaxin Cement Jizzakh"
    observe(conn, run, 100, plant=name, sector="ippu", subsector="cement_process", tier=2)
    observe(conn, run, None, plant=name, subsector="cement_fuel", gas="CO2e", co2e=(50, "AR5"), tier=2)
    observe(conn, run, None, plant=name, sector="ippu", subsector="lime_process", missing="not reported", tier=1)
    conn.row_factory = psycopg.rows.dict_row
    try:
        [plant] = main.point_sources(conn, "plants")
    finally:
        conn.row_factory = psycopg.rows.tuple_row
    assert plant["missing_reason"] is None
    assert [(y["year"], y["scope1_tco2e"], y["data_tier"]) for y in plant["years"]] == [(2025, 150, 2)]
