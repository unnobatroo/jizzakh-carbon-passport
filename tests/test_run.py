"""The live run from the stored source files, and the API that serves it. No network needed."""

import psycopg
import pytest
from fastapi.testclient import TestClient

from api.main import app, connection
from etl import cement, siat, snapshots
from etl.run import build
from etl.seed import REGION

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
        assert exclusions >= 15


def test_regional_gas_is_counted_once(run):
    """Shared gas plus kiln gas equals what SIAT reports, and a kiln on coal takes none."""
    conn, run_id = run
    totals = dict(conn.execute("SELECT year, sum(mass_t) FROM activity_observations WHERE inventory_run_id = %s AND gas = 'CO2' AND "
                               "(subsector = 'natural_gas' OR subsector = 'cement_fuel' AND source_ref LIKE %s) GROUP BY year", [run_id, "%Kiln on gas%"]).fetchall())
    gas = siat.load("gas").region
    for year in (2019, 2021, 2022, 2025):
        assert totals[year] / gas[year] == pytest.approx(totals[2025] / gas[2025])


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
        assert "cement_jizzakh_cement_mcj" in {e["subsector"] for e in p["exclusions"]}


def test_api_time_series_and_errors(client):
    s = client.get(f"/api/v1/passports/{REGION}/timeseries").json()
    assert [y["year"] for y in s["years"]] == list(range(2015, 2026))
    assert client.get("/api/v1/passports/9999").status_code == 404
    assert client.get(f"/api/v1/passports/{REGION}", params={"run": "nope"}).status_code == 404
    assert client.get(f"/api/v1/passports/{REGION}", params={"year": 1990}).status_code == 404
