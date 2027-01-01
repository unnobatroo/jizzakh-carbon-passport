"""The live run from the stored source files. No network needed."""

import pint
import psycopg
import pytest

from etl import cement, greenness, land_cover, siat
from etl.run import build
from etl.seed import load_factors
from etl.shares import national


def test_every_unit_has_every_year_and_the_region_is_the_sum(run):
    conn, run_id = run
    rows = conn.execute(
        "SELECT year, count(*), sum(gross_scope1_tco2e) FILTER (WHERE unit_type = 'district'), "
        "max(gross_scope1_tco2e) FILTER (WHERE unit_type = 'region'), min(scope1_low_tco2e), bool_and(uncertainty_low_tco2e "
        "<= net_territorial_tco2e AND net_territorial_tco2e <= uncertainty_high_tco2e), min(jsonb_array_length(exclusions_json)) "
        "FROM passport_values JOIN spatial_units u ON u.id = spatial_unit_id WHERE inventory_run_id = %s GROUP BY year",
        [run_id],
    ).fetchall()
    assert {r[0] for r in rows} == set(range(2015, 2026))
    for _, units, districts, region, lowest, in_order, exclusions in rows:
        assert units == 14
        assert districts == pytest.approx(region)
        assert lowest > 0
        assert in_order
        assert exclusions >= 14


def test_regional_gas_is_counted_once(run):
    """Shared gas plus kiln gas equals what SIAT reports, and a kiln on coal takes none."""
    conn, run_id = run
    totals = dict(
        conn.execute(
            "SELECT year, sum(mass_t) FROM activity_observations WHERE inventory_run_id = %s AND gas = 'CO2' AND "
            "(subsector = 'natural_gas' OR subsector = 'cement_fuel' AND source_ref LIKE %s) GROUP BY year",
            [run_id, "%Kiln on gas%"],
        ).fetchall()
    )
    gas = siat.load("gas").region
    for year in (2019, 2021, 2022, 2025):
        assert totals[year] / gas[year] == pytest.approx(totals[2025] / gas[2025])


def test_the_open_question_about_kiln_gas(run):
    """What the page says in web/src/Trust.tsx: the region's emissions if a plant's gas had not been in the regional total."""
    conn, run_id = run
    missing = {
        (plant, year): kt
        for plant, year, kt in conn.execute(
            "WITH gas AS (SELECT year, sum(mass_t * gwp100) / sum(mass_t) FILTER (WHERE o.gas = 'CO2') AS co2e_per_co2 FROM activity_observations o "
            "JOIN gwp_values g ON g.gas = o.gas AND gwp_ar_version = 'AR5' WHERE inventory_run_id = %s AND subsector IN ('natural_gas', 'gas_distribution_leaks') GROUP BY year) "
            "SELECT p.name, year, round(mass_t * co2e_per_co2 / 1000) FROM activity_observations o JOIN gas USING (year) JOIN point_sources p ON p.id = point_source_id "
            "WHERE inventory_run_id = %s AND o.subsector = 'cement_fuel' AND mass_t > 0 AND o.source_ref LIKE %s",
            [run_id, run_id, "%Kiln on gas%"],
        )
    }
    earlier = [missing.pop((cement.AMMC, y)) for y in range(2015, 2024)]
    assert (min(earlier), max(earlier)) == (148, 190)
    assert missing == {(cement.AMMC, 2024): 87, (cement.HUAXIN, 2020): 72, (cement.HUAXIN, 2021): 190}


def test_regional_totals_match_a_calculation_with_units(run):
    """Every x1000 in the loader is a chance to slip. Here pint does the conversions, from the units the sources state.

    Not covered: land use, manure spread on soils, kiln process and fuel CO2, and the split between districts.
    """
    conn, run_id = run
    year = 2019
    u = pint.UnitRegistry()
    for definition in ("head = [animal]", "mln_m3 = 1e6 * m ** 3", "t_N = [nitrogen]", "t_N2O_N = 44 / 28 * t"):
        u.define(definition)
    factors = load_factors(conn, year)

    def factor(activity, gas=None):
        row = factors[activity, gas]
        return u.Quantity(row["value"], row["unit"].replace("/yr", "").replace("N2O-N", "N2O_N"))

    def region(name, unit):
        return u.Quantity(siat.load(name).region[year], unit)

    def scaled(column, unit, driver):
        return (
            u.Quantity(national()[column][year], unit)
            * siat.load(driver).region[year]
            / siat.load(driver).country[year]
        )

    # Kiln power and gas are booked at the plants. Power is added back here; gas leaves the regional total. In 2019 all kilns ran on gas.
    got = {
        (s, g): m
        for s, g, m in conn.execute(
            "SELECT CASE WHEN subsector IN ('grid_electricity', 'cement_electricity') THEN 'electricity' ELSE subsector END, gas, "
            "sum(coalesce(mass_t, emissions_tco2e)) FROM activity_observations WHERE inventory_run_id = %s AND year = %s GROUP BY 1, 2",
            [run_id, year],
        )
    }
    gas_co2 = factor("natural_gas_heat_content") * factor("natural_gas", "CO2")
    gas = region("gas", "mln_m3") - u.Quantity(got["cement_fuel", "CO2"], "t") / gas_co2
    cows, lpg = region("cows", "kilohead"), region("lpg", "t")
    herds = {
        "dairy_cattle": cows,
        "other_cattle": region("cattle", "kilohead") - cows,
        "sheep": region("sheep_goats", "kilohead"),
        "horses": region("horses", "head"),
    }
    want = {
        (f"{part}_{animal}", species): heads * factor(f"{part}_{animal}", species)
        for animal, heads in herds.items()
        for part, species in (("enteric", "CH4"), ("manure", "CH4"), ("manure", "N2O"))
    }
    want |= {
        ("natural_gas", "CO2"): gas * gas_co2,
        ("gas_distribution_leaks", "CH4_fossil"): gas * factor("gas_distribution_leaks", "CH4_fossil"),
        ("lpg", "CO2"): lpg * factor("lpg_heat_content") * factor("lpg", "CO2"),
        ("electricity", "CO2"): region("electricity", "GWh") * factor("grid_electricity", "CO2"),
        ("road", "CO2e"): scaled("road_ggco2e", "Gg", "cars"),
        # The national inventory states these in CO2e, with AR5 potentials.
        ("household_landfill", "CH4"): scaled("household_landfill_ch4_ggco2e", "Gg", "population") / 28,
        ("household_wastewater", "CH4"): scaled("household_wastewater_ch4_ggco2e", "Gg", "population") / 28,
        ("household_wastewater", "N2O"): scaled("household_wastewater_n2o_ggco2e", "Gg", "population") / 265,
        ("fertiliser", "N2O"): scaled("fertiliser_n_kt", "kilot_N", "irrigated_sown")
        * factor("managed_soils_direct", "N2O")
        * (1 + factors["soils_indirect_ratio", "N2O"]["value"]),
    }
    for key, mass in want.items():
        assert got[key] == pytest.approx(mass.m_as("t")), key


def test_rows_can_be_recomputed_from_their_activity(run):
    conn, run_id = run
    without = conn.execute(
        "SELECT DISTINCT subsector FROM activity_observations WHERE inventory_run_id = %s AND missing_reason IS NULL "
        "AND num_nonnulls(activity_value, activity_unit) < 2 ORDER BY 1",
        [run_id],
    ).fetchall()
    assert without == [("annual_cropland",), ("solar_power",)]  # both zero by nature, as their source_ref says
    checked, wrong = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE abs(o.mass_t - o.activity_value * f.value) > 1e-9 * o.mass_t) "
        "FROM activity_observations o JOIN emission_factors f ON f.id = o.emission_factor_id WHERE o.inventory_run_id = %s "
        "AND f.unit IN ('t/TJ', 't/mln_m3', 't/MWh', 't/head/yr')",
        [run_id],
    ).fetchone()
    assert checked > 2000 and wrong == 0


def test_kiln_is_zero_before_it_opened_and_the_grinding_plant_has_no_kiln_co2(run):
    conn, run_id = run
    kilns = {
        (n, y, s): m
        for n, y, s, m in conn.execute(
            "SELECT name, year, o.subsector, mass_t FROM activity_observations o JOIN point_sources p ON p.id = point_source_id "
            "WHERE inventory_run_id = %s",
            [run_id],
        )
    }
    assert all(kilns[cement.HUAXIN, y, "cement_process"] == 0 for y in range(2015, 2020))
    assert kilns[cement.HUAXIN, 2020, "cement_process"] > 0
    assert kilns[cement.HUAXIN, 2025, "cement_process"] == 792_900
    assert kilns[cement.AMMC, 2025, "cement_process"] == kilns[cement.AMMC, 2025, "cement_fuel"] == 0
    assert kilns[cement.AMMC, 2015, "cement_process"] > 0  # its kiln ran from 2014 to mid-2024


def test_jizzax_sement_starts_in_2024_and_the_range_covers_both_ways_to_scale_it(run):
    conn, run_id = run
    rows = {
        (y, s): (m, m * (1 - low / 100), m * (1 + high / 100))
        for y, s, m, low, high in conn.execute(
            "SELECT year, o.subsector, mass_t, uncertainty_low_pct, uncertainty_high_pct FROM activity_observations o JOIN point_sources p "
            "ON p.id = point_source_id WHERE inventory_run_id = %s AND name = %s AND scope = 'scope_1'",
            [run_id, cement.JIZZAX],
        )
    }
    kiln = ("cement_process", "cement_fuel")
    assert all(rows[y, s][0] == 0 for y in range(2015, 2024) for s in kiln)
    assert sum(rows[2025, s][0] for s in kiln) == pytest.approx(496_900)
    assert sum(rows[2024, s][0] for s in kiln) == pytest.approx(496_900 * 12 / 49, rel=1e-3)
    assert sum(rows[2024, s][2] for s in kiln) > 496_900 * 5 / 12  # five months of twelve


def test_ammc_carries_the_range_of_the_default_rates_it_uses(run):
    conn, run_id = run
    ranges = dict(
        conn.execute(
            "SELECT year, uncertainty_low_pct FROM activity_observations o JOIN point_sources p ON p.id = point_source_id "
            "WHERE inventory_run_id = %s AND name = %s AND o.subsector = 'cement_electricity'",
            [run_id, cement.AMMC],
        )
    )
    assert ranges[2020] == pytest.approx((15**2 + 60**2 + 30**2) ** 0.5)
    assert ranges[2025] == pytest.approx(15)  # surveyed


def test_lost_forest_stops_growing(run):
    conn, run_id = run
    areas = dict(
        conn.execute(
            "SELECT year, sum(activity_value) FROM activity_observations WHERE inventory_run_id = %s AND subsector = 'forest' "
            "GROUP BY 1",
            [run_id],
        )
    )
    woods = land_cover.forest().values()
    assert areas[2015] == pytest.approx(sum(w["mask"] - sum(w[f"loss_{y}"] for y in range(2001, 2015)) for w in woods))
    assert areas[2023] - areas[2022] == pytest.approx(-sum(w["loss_2022"] for w in woods))


def test_each_year_uses_its_own_grid_factor_and_plant_power_stays_inside_the_region(run):
    conn, run_id = run
    region = siat.load("electricity").region
    totals = dict(
        conn.execute(
            "SELECT year, sum(mass_t) FROM activity_observations WHERE inventory_run_id = %s AND scope = 'scope_2' GROUP BY 1",
            [run_id],
        )
    )
    for year, factor in ((2019, 0.569), (2023, 0.569), (2024, 0.494), (2025, 0.456)):
        assert totals[year] == pytest.approx(region[year] * 1000 * factor)


def test_sites_stand_in_the_district_they_are_listed_under(run):
    conn, _ = run
    wrong = conn.execute(
        "SELECT p.name FROM point_sources p JOIN spatial_unit_versions v ON v.spatial_unit_id = p.reporting_district_id "
        "WHERE assignment_basis = 'map_position' AND NOT ST_Covers(v.geom, p.geom)"
    ).fetchall()
    assert wrong == []


def test_greenness_is_stored_from_2019_and_changes_no_total(run, monkeypatch):
    conn, run_id = run
    for year, count, low, high in conn.execute(
        "SELECT year, count(ndvi_p90), min(ndvi_p90), max(ndvi_p90) FROM land_cover_metrics "
        "WHERE inventory_run_id = %s GROUP BY year",
        [run_id],
    ).fetchall():
        assert count == (14 if year >= 2019 else 0)
        assert count == 0 or 0.1 < low < high < 1

    def passports(run_id):
        with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
            return cur.execute(
                "SELECT * FROM passport_values WHERE inventory_run_id = %s ORDER BY spatial_unit_id, year", [run_id]
            ).fetchall()

    zeros = {key: (0.0, ha) for key, (_, ha) in greenness.load().items()}
    monkeypatch.setattr(greenness, "load", lambda: zeros)
    with conn.transaction(force_rollback=True):
        real, zeroed = passports(run_id), passports(build(conn, "greenness-zeroed"))
    assert len(real) == len(zeroed) == 14 * 11
    for a, b in zip(real, zeroed, strict=True):
        for column in a.keys() - {"inventory_run_id"}:
            # Summing in another order moves the last digits of a float
            same = pytest.approx(b[column], abs=1e-6) if isinstance(b[column], float) else b[column]
            assert a[column] == same, column


def test_ranges_do_not_shrink_when_growth_and_clearing_cancel(run):
    """In 2017 cleared orchards released almost exactly what the young ones took up."""
    conn, run_id = run
    ranges = {
        y: (v, low, high)
        for y, v, low, high in conn.execute(
            "SELECT year, lulucf_net_flux_tco2e, lulucf_low_tco2e, lulucf_high_tco2e FROM passport_values p JOIN spatial_units u "
            "ON u.id = p.spatial_unit_id WHERE inventory_run_id = %s AND unit_type = 'region'",
            [run_id],
        )
    }
    flux, low, high = ranges[2017]
    assert low < flux - 25_000 and high > flux + 25_000


def test_soil_n2o_range_holds_the_direct_factor(run):
    conn, run_id = run
    [(low, high)] = conn.execute(
        "SELECT DISTINCT uncertainty_low_pct, uncertainty_high_pct FROM activity_observations "
        "WHERE inventory_run_id = %s AND subsector = 'fertiliser'",
        [run_id],
    ).fetchall()
    # nitrogen 30%, direct factor -70% to +200%, and the indirect ratio's -90% to +300% on a quarter of the sum
    assert (low, high) == (pytest.approx(79.4, abs=0.1), pytest.approx(215.7, abs=0.1))


def test_manure_on_soils_counts_each_rate_only_for_its_own_part(run):
    conn, run_id = run
    [(low, high)] = conn.execute(
        "SELECT DISTINCT uncertainty_low_pct, uncertainty_high_pct FROM activity_observations "
        "WHERE inventory_run_id = %s AND subsector = 'manure_on_soils_other_cattle'",
        [run_id],
    ).fetchall()
    # 85% of the sum is spread manure (-74% to +214%), 15% comes from storage (-100% to +320%); herd 5% and nitrogen 50% move both
    assert (low, high) == (pytest.approx(81.5, abs=0.1), pytest.approx(194.0, abs=0.1))


def test_zafarobods_cement_range_follows_the_kilns_output(run):
    conn, run_id = run
    low, value, high = conn.execute(
        "SELECT scope1_low_tco2e, gross_scope1_tco2e, scope1_high_tco2e FROM passport_values p JOIN spatial_units u "
        "ON u.id = p.spatial_unit_id WHERE inventory_run_id = %s AND year = 2024 AND code = '1708225'",
        [run_id],
    ).fetchone()
    [kiln] = conn.execute(
        "SELECT sum(mass_t) FROM activity_observations o JOIN point_sources p ON p.id = point_source_id "
        "WHERE inventory_run_id = %s AND year = 2024 AND name = %s AND scope = 'scope_1'",
        [run_id, cement.HUAXIN],
    ).fetchone()
    assert value - low > 0.40 * kiln and high - value > 0.60 * kiln  # OUTPUT_RANGE of the whole kiln, not of each half


def test_electricity_carried_back_says_so_and_has_the_wider_range(run):
    conn, run_id = run
    rows = {
        y: (m, h)
        for y, m, h in conn.execute(
            "SELECT DISTINCT year, series_method, uncertainty_high_pct FROM activity_observations "
            "WHERE inventory_run_id = %s AND subsector = 'grid_electricity'",
            [run_id],
        )
    }
    assert rows[2015][0] == "spliced_surrogate" and rows[2016][0] == "uncalibrated_proxy"
    assert rows[2015][1] > rows[2016][1]
