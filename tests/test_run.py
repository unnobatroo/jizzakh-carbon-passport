"""The live run from the stored source files, and the API that serves it. No network needed."""

import pint
import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app, connection
from etl import cement, greenness, land_cover, siat, snapshots
from etl import seed as seeds
from etl.run import build, national
from etl.seed import REGION, load_factors
from tests.test_database import new_run, observe

HUAXIN_DISTRICT, AMMC_DISTRICT = "1708225", "1708235"


def table(header, *rows):
    return "\n".join([f"Code,Klassifikator,{header}", *rows]).encode()


def test_siat_zero_means_missing_unless_the_districts_add_up():
    t = siat.parse(table("2023,2022,2021", "1708,R,30,30,30", "1708201,A,30,0,20", "1708204,B,0,0,0"))
    assert t.districts["1708204"] == {2023: 0}  # A alone makes the total, so B's zero is real
    assert t.districts["1708201"] == {2023: 30}  # 2022 is all zeros, 2021 adds up to 20 of 30
    assert t.region == {2023: 30, 2022: 30, 2021: 30}


def test_siat_years_follow_the_header_not_the_position():
    t = siat.parse(table("2020,2010,2015", "1708,R,3,1,2"))
    assert t.region == {2020: 3, 2010: 1, 2015: 2}


def test_the_latest_quarter_stands_for_its_year():
    assert siat.parse(table("2026-Q4,2026-Q3", "1708,R,4,3")).region == {2026: 4}
    assert siat.parse(table("2026-Q3,2026-Q4", "1708,R,3,0.0")).region == {2026: 3}  # not published yet
    assert siat.parse(table("2026,2026-Q1", "1708,R,9,2")).region == {2026: 9}
    # a district's real zero in the full year is not filled from a quarter
    assert siat.parse(table("2026-Q3,2026", "1708,R,90,100", "1708201,A,10,0", "1708204,B,80,100")).districts == {"1708201": {2026: 0}, "1708204": {2026: 100}}


def test_zomin_and_zarbdor_are_rebuilt_on_todays_boundaries():
    old = {siat.ZOMIN: {2017: 90, 2018: 60}, siat.ZARBDOR: {2017: 10, 2018: 40}}
    new = siat.on_current_boundaries(old)
    assert new[siat.ZOMIN] == {2017: 60, 2018: 60}
    assert new[siat.ZARBDOR] == {2017: 40, 2018: 40}


def test_a_changed_source_file_is_refused(tmp_path):
    snapshots.save("a.csv", "https://example.org", "test", b"1", tmp_path)
    assert snapshots.read("a.csv", tmp_path) == b"1"
    (tmp_path / "a.csv").write_bytes(b"2")
    with pytest.raises(ValueError, match="checksum"):
        snapshots.read("a.csv", tmp_path)


def test_kiln_fuel_in_the_survey_is_not_natural_gas():
    h = cement.survey()[cement.HUAXIN]
    terajoules = h["cement_kt"] * h["clinker_ratio"] * h["kcal_per_kg_clinker"] * 4.184 / 1000
    assert h["fuel_kt"] * 1000 / terajoules > 90  # t CO2 per TJ: gas is 56, coal about 96


@pytest.fixture(scope="module")
def run(database_url):
    """One real run, rolled back at the end."""
    with psycopg.connect(database_url) as conn:
        yield conn, build(conn, "live")
        conn.rollback()


def test_every_unit_has_every_year_and_the_region_is_the_sum(run):
    conn, run_id = run
    rows = conn.execute(
        "SELECT year, count(*), sum(gross_scope1_tco2e) FILTER (WHERE unit_type = 'district'), "
        "max(gross_scope1_tco2e) FILTER (WHERE unit_type = 'region'), min(scope1_low_tco2e), bool_and(uncertainty_low_tco2e "
        "<= net_territorial_tco2e AND net_territorial_tco2e <= uncertainty_high_tco2e), min(jsonb_array_length(exclusions_json)) "
        "FROM passport_values JOIN spatial_units u ON u.id = spatial_unit_id WHERE inventory_run_id = %s GROUP BY year", [run_id]).fetchall()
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
    totals = dict(conn.execute("SELECT year, sum(mass_t) FROM activity_observations WHERE inventory_run_id = %s AND gas = 'CO2' AND "
                               "(subsector = 'natural_gas' OR subsector = 'cement_fuel' AND source_ref LIKE %s) GROUP BY year", [run_id, "%Kiln on gas%"]).fetchall())
    gas = siat.load("gas").region
    for year in (2019, 2021, 2022, 2025):
        assert totals[year] / gas[year] == pytest.approx(totals[2025] / gas[2025])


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

    def region(name, unit): return u.Quantity(siat.load(name).region[year], unit)
    def scaled(column, unit, driver):
        return u.Quantity(national()[column][year], unit) * siat.load(driver).region[year] / siat.load(driver).country[year]

    # Kiln power and gas are booked at the plants. Power is added back here; gas leaves the regional total. In 2019 all kilns ran on gas.
    got = {(s, g): m for s, g, m in conn.execute(
        "SELECT CASE WHEN subsector IN ('grid_electricity', 'cement_electricity') THEN 'electricity' ELSE subsector END, gas, "
        "sum(coalesce(mass_t, emissions_tco2e)) FROM activity_observations WHERE inventory_run_id = %s AND year = %s GROUP BY 1, 2", [run_id, year])}
    gas_co2 = factor("natural_gas_heat_content") * factor("natural_gas", "CO2")
    gas = region("gas", "mln_m3") - u.Quantity(got["cement_fuel", "CO2"], "t") / gas_co2
    cows, lpg = region("cows", "kilohead"), region("lpg", "t")
    herds = {"dairy_cattle": cows, "other_cattle": region("cattle", "kilohead") - cows,
             "sheep": region("sheep_goats", "kilohead"), "horses": region("horses", "head")}
    want = {(f"{part}_{animal}", species): heads * factor(f"{part}_{animal}", species) for animal, heads in herds.items()
            for part, species in (("enteric", "CH4"), ("manure", "CH4"), ("manure", "N2O"))}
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
        ("fertiliser", "N2O"): scaled("fertiliser_n_kt", "kilot_N", "irrigated_sown") * factor("managed_soils_direct", "N2O")
        * (1 + factors["soils_indirect_ratio", "N2O"]["value"]),
    }
    for key, mass in want.items():
        assert got[key] == pytest.approx(mass.m_as("t")), key


def test_rows_can_be_recomputed_from_their_activity(run):
    conn, run_id = run
    without = conn.execute("SELECT DISTINCT subsector FROM activity_observations WHERE inventory_run_id = %s AND missing_reason IS NULL "
                           "AND num_nonnulls(activity_value, activity_unit) < 2 ORDER BY 1", [run_id]).fetchall()
    assert without == [("annual_cropland",), ("solar_power",)]  # both zero by nature, as their source_ref says
    checked, wrong = conn.execute(
        "SELECT count(*), count(*) FILTER (WHERE abs(o.mass_t - o.activity_value * f.value) > 1e-9 * o.mass_t) "
        "FROM activity_observations o JOIN emission_factors f ON f.id = o.emission_factor_id WHERE o.inventory_run_id = %s "
        "AND f.unit IN ('t/TJ', 't/mln_m3', 't/MWh', 't/head/yr')", [run_id]).fetchone()
    assert checked > 2000 and wrong == 0


def test_kiln_is_zero_before_it_opened_and_the_grinding_plant_has_no_kiln_co2(run):
    conn, run_id = run
    kilns = {(n, y, s): m for n, y, s, m in conn.execute(
        "SELECT name, year, o.subsector, mass_t FROM activity_observations o JOIN point_sources p ON p.id = point_source_id "
        "WHERE inventory_run_id = %s", [run_id])}
    assert all(kilns[cement.HUAXIN, y, "cement_process"] == 0 for y in range(2015, 2020))
    assert kilns[cement.HUAXIN, 2020, "cement_process"] > 0
    assert kilns[cement.HUAXIN, 2025, "cement_process"] == 792_900
    assert kilns[cement.AMMC, 2025, "cement_process"] == kilns[cement.AMMC, 2025, "cement_fuel"] == 0
    assert kilns[cement.AMMC, 2015, "cement_process"] > 0  # its kiln ran from 2014 to mid-2024


def test_jizzax_sement_starts_in_2024_and_the_range_covers_both_ways_to_scale_it(run):
    conn, run_id = run
    rows = {(y, s): (m, m * (1 - low / 100), m * (1 + high / 100)) for y, s, m, low, high in conn.execute(
        "SELECT year, o.subsector, mass_t, uncertainty_low_pct, uncertainty_high_pct FROM activity_observations o JOIN point_sources p "
        "ON p.id = point_source_id WHERE inventory_run_id = %s AND name = %s AND scope = 'scope_1'", [run_id, cement.JIZZAX])}
    kiln = ("cement_process", "cement_fuel")
    assert all(rows[y, s][0] == 0 for y in range(2015, 2024) for s in kiln)
    assert sum(rows[2025, s][0] for s in kiln) == pytest.approx(496_900)
    assert sum(rows[2024, s][0] for s in kiln) == pytest.approx(496_900 * 12 / 49, rel=1e-3)
    assert sum(rows[2024, s][2] for s in kiln) > 496_900 * 5 / 12  # five months of twelve


def test_ammc_carries_the_range_of_the_default_rates_it_uses(run):
    conn, run_id = run
    ranges = dict(conn.execute("SELECT year, uncertainty_low_pct FROM activity_observations o JOIN point_sources p ON p.id = point_source_id "
                               "WHERE inventory_run_id = %s AND name = %s AND o.subsector = 'cement_electricity'", [run_id, cement.AMMC]))
    assert ranges[2020] == pytest.approx((15**2 + 60**2 + 30**2) ** 0.5)
    assert ranges[2025] == pytest.approx(15)  # surveyed


def test_lost_forest_stops_growing(run):
    conn, run_id = run
    areas = dict(conn.execute("SELECT year, sum(activity_value) FROM activity_observations WHERE inventory_run_id = %s AND subsector = 'forest' "
                              "GROUP BY 1", [run_id]))
    woods = land_cover.forest().values()
    assert areas[2015] == pytest.approx(sum(w["mask"] - sum(w[f"loss_{y}"] for y in range(2001, 2015)) for w in woods))
    assert areas[2023] - areas[2022] == pytest.approx(-sum(w["loss_2022"] for w in woods))


def test_each_year_uses_its_own_grid_factor_and_plant_power_stays_inside_the_region(run):
    conn, run_id = run
    region = siat.load("electricity").region
    totals = dict(conn.execute("SELECT year, sum(mass_t) FROM activity_observations WHERE inventory_run_id = %s AND scope = 'scope_2' GROUP BY 1", [run_id]))
    for year, factor in ((2019, 0.569), (2023, 0.569), (2024, 0.494), (2025, 0.456)):
        assert totals[year] == pytest.approx(region[year] * 1000 * factor)


def test_sites_stand_in_the_district_they_are_listed_under(run):
    conn, _ = run
    wrong = conn.execute(
        "SELECT p.name FROM point_sources p JOIN spatial_unit_versions v ON v.spatial_unit_id = p.reporting_district_id "
        "WHERE assignment_basis = 'map_position' AND NOT ST_Covers(v.geom, p.geom)").fetchall()
    assert wrong == []


def test_greenness_is_stored_from_2019_and_changes_no_total(run, monkeypatch):
    conn, run_id = run
    for year, count, low, high in conn.execute("SELECT year, count(ndvi_p90), min(ndvi_p90), max(ndvi_p90) FROM land_cover_metrics "
                                               "WHERE inventory_run_id = %s GROUP BY year", [run_id]).fetchall():
        assert count == (14 if year >= 2019 else 0)
        assert count == 0 or 0.1 < low < high < 1

    def passports(run_id):
        with conn.cursor(row_factory=psycopg.rows.dict_row) as cur:
            return cur.execute("SELECT * FROM passport_values WHERE inventory_run_id = %s ORDER BY spatial_unit_id, year", [run_id]).fetchall()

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
    ranges = {y: (v, low, high) for y, v, low, high in conn.execute(
        "SELECT year, lulucf_net_flux_tco2e, lulucf_low_tco2e, lulucf_high_tco2e FROM passport_values p JOIN spatial_units u "
        "ON u.id = p.spatial_unit_id WHERE inventory_run_id = %s AND unit_type = 'region'", [run_id])}
    flux, low, high = ranges[2017]
    assert low < flux - 25_000 and high > flux + 25_000


def test_soil_n2o_range_holds_the_direct_factor(run):
    conn, run_id = run
    [(low, high)] = conn.execute("SELECT DISTINCT uncertainty_low_pct, uncertainty_high_pct FROM activity_observations "
                                 "WHERE inventory_run_id = %s AND subsector = 'fertiliser'", [run_id]).fetchall()
    # nitrogen 30%, direct factor -70% to +200%, and the indirect ratio's -90% to +300% on a quarter of the sum
    assert (low, high) == (pytest.approx(79.4, abs=0.1), pytest.approx(215.7, abs=0.1))


def test_electricity_carried_back_says_so_and_has_the_wider_range(run):
    conn, run_id = run
    rows = {y: (m, h) for y, m, h in conn.execute("SELECT DISTINCT year, series_method, uncertainty_high_pct FROM activity_observations "
                                                  "WHERE inventory_run_id = %s AND subsector = 'grid_electricity'", [run_id])}
    assert rows[2015][0] == "spliced_surrogate" and rows[2016][0] == "uncalibrated_proxy"
    assert rows[2015][1] > rows[2016][1]


def test_an_edited_plant_replaces_the_loaded_one_and_an_unknown_district_is_refused(conn, monkeypatch):
    real = seeds._read

    def edited(district):
        return lambda path: [r | {"district": district} if r["name"] == cement.AMMC else r for r in real(path)] if "point_sources" in path else real(path)

    monkeypatch.setattr(seeds, "_read", edited(HUAXIN_DISTRICT))
    seeds.seed(conn)
    assert conn.execute("SELECT code FROM spatial_units u JOIN point_sources p ON p.reporting_district_id = u.id WHERE p.name = %s",
                        [cement.AMMC]).fetchone()[0] == HUAXIN_DISTRICT
    monkeypatch.setattr(seeds, "_read", edited("1708999"))
    with pytest.raises(ValueError, match="1708999"):
        seeds.seed(conn)


def test_a_plant_in_a_published_run_stays_in_its_district(conn, monkeypatch):
    real = seeds._read
    run_id = new_run(conn)
    observe(conn, run_id, 100, plant=cement.AMMC, sector="ippu", subsector="cement_process", gas="CO2")
    conn.execute("UPDATE inventory_runs SET is_published = true WHERE id = %s", [run_id])
    seeds.seed(conn)  # the same seeds change nothing
    monkeypatch.setattr(seeds, "_read", lambda path: [r | {"district": HUAXIN_DISTRICT} if r["name"] == cement.AMMC else r for r in real(path)] if "point_sources" in path else real(path))
    with pytest.raises(ValueError, match="totals are frozen"):
        seeds.seed(conn)


@pytest.fixture(scope="module")
def client(run):
    conn, _ = run
    app.dependency_overrides[connection] = lambda: conn
    conn.row_factory = psycopg.rows.dict_row
    yield TestClient(app)
    conn.row_factory = psycopg.rows.tuple_row
    app.dependency_overrides.clear()


def test_api_passport_adds_up_and_names_what_is_missing(client):
    for code in (REGION, HUAXIN_DISTRICT, AMMC_DISTRICT):
        p = client.get(f"/api/v1/passports/{code}", params={"year": 2025, "run": "latest"}).json()
        parts = {s: sum(c["tco2e"] for c in p["components"] if c["scope"] == s) for s in ("scope_1", "scope_2", "lulucf")}
        assert parts["scope_1"] == pytest.approx(p["gross_scope1_tco2e"]["value"])
        assert parts["scope_2"] == pytest.approx(p["gross_scope2_tco2e"]["value"])
        assert p["net_territorial_tco2e"]["value"] == pytest.approx(parts["scope_1"] + parts["lulucf"])
        assert p["run"]["is_published"] is False
        [road] = [c["tco2e"] for c in p["components"] if c["subsector"] == "road"]
        assert p["possible_overlaps"][0]["up_to_tco2e"] == pytest.approx(0.5258 * road)
        assert "lime_glass_bricks" in {e["subsector"] for e in p["exclusions"]}


def test_api_shows_a_calculation_that_gives_the_figure(client):
    """What the page prints must multiply out: region x share x factor x warming."""
    region = {(c["scope"], c["subsector"]): c for c in client.get(f"/api/v1/passports/{REGION}").json()["components"]}
    multiplied = 0
    for code in (REGION, HUAXIN_DISTRICT, AMMC_DISTRICT):
        for c in client.get(f"/api/v1/passports/{code}").json()["components"]:
            assert c["files"] or c["tco2e"] == 0, c["subsector"]
            assert sum(k["tco2e"] for k in c["calculations"]) == pytest.approx(c["tco2e"])
            for k in c["calculations"]:
                if k["factor"]:
                    multiplied += 1
                    assert k["activity_value"] * k["factor"]["value"] * k["gwp100"] == pytest.approx(k["tco2e"], rel=0.002)
                if k["region_activity"] is not None and k["shared_by"]:
                    whole = sum(r["activity_value"] for r in region[c["scope"], c["subsector"]]["calculations"] if r["gas"] == k["gas"])
                    assert k["region_activity"] == pytest.approx(whole)
    assert multiplied > 50


def test_parts_of_the_rings_add_up_and_greenness_stays_out(client):
    for unit in client.get("/api/v1/passports").json()["units"]:
        for y in unit["years"]:
            for scope, figure in (("scope_1", "gross_scope1_tco2e"), ("scope_2", "gross_scope2_tco2e"), ("lulucf", "lulucf_net_flux_tco2e")):
                parts, f = [p for p in y["parts"] if p["scope"] == scope], y[figure]
                assert sum(p["tco2e"] for p in parts) == pytest.approx(f["value"], abs=1e-6)
                for side in ("low", "high"):  # parts are independent, so their half-widths add in quadrature to the figure's
                    assert sum((p[side] - p["tco2e"]) ** 2 for p in parts) ** 0.5 == pytest.approx(abs(f[side] - f["value"]), abs=1e-6)
            assert (y["ndvi_p90"] is None) == (y["year"] < 2019)


def test_api_time_series_and_errors(client):
    s = client.get(f"/api/v1/passports/{REGION}/timeseries").json()
    assert [y["year"] for y in s["years"]] == list(range(2015, 2026))
    assert client.get("/api/v1/passports/9999").status_code == 404
    assert client.get(f"/api/v1/passports/{REGION}", params={"run": "nope"}).status_code == 404
    assert client.get(f"/api/v1/passports/{REGION}", params={"year": 1990}).status_code == 404


def test_map_endpoints_agree_with_the_passports(client):
    overview = client.get("/api/v1/passports").json()
    assert len(overview["units"]) == 14
    outlines = client.get("/api/v1/layers/geojson").json()["features"]
    assert {f["properties"]["code"] for f in outlines} == {u["unit"]["code"] for u in overview["units"]} - {REGION}
    notes = {u["unit"]["code"]: {(n["kind"], n["year"], n["year_to"]) for n in u["notes"]} for u in overview["units"]}
    assert {("assumed_output", 2015, 2020), ("kiln_stopped", 2025, 2025), ("series_break", 2025, 2025)} <= notes[AMMC_DISTRICT] <= notes[REGION]
    assert {("kiln_opened", 2020, 2020), ("estimated_output", 2020, 2024)} <= notes[HUAXIN_DISTRICT]
    assert notes["1708401"] == {("series_break", 2025, 2025)}  # Jizzakh city has cattle but no kiln
    plants = {p["name"]: p for p in client.get("/api/v1/point-sources").json()}
    assert plants[cement.HUAXIN]["years"][0]["scope1_tco2e"] == 0
    assert plants[cement.HUAXIN]["years"][-1]["scope1_tco2e"] == pytest.approx(1_422_600)
    assert ("kiln_opened", 2024, 2024) in notes[AMMC_DISTRICT]
    assert [y["year"] for y in plants[cement.DAL]["years"]] == [2025]
    for p in plants.values():  # no figure means a reason and no years, never a zero; solar is a real zero
        assert (p["missing_reason"] is None) == bool(p["years"]) == (p["kind"] in ("cement", "solar")), p["name"]
        if p["kind"] == "solar":
            assert all(y["scope1_tco2e"] == y["scope2_tco2e"] == 0 for y in p["years"])
    assert {y["year"]: y["t_per_mwh"] for y in overview["grid_factor"]} == dict.fromkeys(range(2015, 2024), 0.569) | {2024: 0.494, 2025: 0.456}
