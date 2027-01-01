"""The API over the live run."""

import psycopg
import pytest

from api.main import point_sources, tidy
from etl import cement
from etl.seed import REGION
from tests.observations import AMMC_DISTRICT, HUAXIN_DISTRICT, new_run, observe


def test_api_passport_adds_up_and_names_what_is_missing(client):
    for code in (REGION, HUAXIN_DISTRICT, AMMC_DISTRICT):
        p = client.get(f"/api/v1/passports/{code}", params={"year": 2025, "run": "latest"}).json()
        parts = {
            s: sum(c["tco2e"] for c in p["components"] if c["scope"] == s) for s in ("scope_1", "scope_2", "lulucf")
        }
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
                    assert k["activity_value"] * k["factor"]["value"] * k["gwp100"] == pytest.approx(
                        k["tco2e"], rel=0.002
                    )
                if k["region_activity"] is not None and k["shared_by"]:
                    whole = sum(
                        r["activity_value"]
                        for r in region[c["scope"], c["subsector"]]["calculations"]
                        if r["gas"] == k["gas"]
                    )
                    assert k["region_activity"] == pytest.approx(whole)
    assert multiplied > 50


def test_parts_of_the_rings_add_up_and_greenness_stays_out(client):
    for unit in client.get("/api/v1/passports").json()["units"]:
        for y in unit["years"]:
            for scope, figure in (
                ("scope_1", "gross_scope1_tco2e"),
                ("scope_2", "gross_scope2_tco2e"),
                ("lulucf", "lulucf_net_flux_tco2e"),
            ):
                parts, f = [p for p in y["parts"] if p["scope"] == scope], y[figure]
                assert sum(p["tco2e"] for p in parts) == pytest.approx(f["value"], abs=1e-6)
                for side in (
                    "low",
                    "high",
                ):  # parts are independent, so their half-widths add in quadrature to the figure's
                    assert sum((p[side] - p["tco2e"]) ** 2 for p in parts) ** 0.5 == pytest.approx(
                        abs(f[side] - f["value"]), abs=1e-6
                    )
            assert (y["ndvi_p90"] is None) == (y["year"] < 2019)


def test_api_time_series_and_errors(client):
    s = client.get(f"/api/v1/passports/{REGION}/timeseries").json()
    assert [y["year"] for y in s["years"]] == list(range(2015, 2026))
    assert client.get("/api/v1/passports/9999").status_code == 404
    assert client.get(f"/api/v1/passports/{REGION}", params={"run": "nope"}).status_code == 404
    assert client.get(f"/api/v1/passports/{REGION}", params={"year": 1990}).status_code == 404
    for strange in (
        f"{REGION}?year=99999999999999999999",
        f"{REGION}?year=-5",
        f"{REGION}?year=abc",
        "%00",
        "<script>",
        f"{REGION}?run=%00",
    ):
        assert client.get(f"/api/v1/passports/{strange}").status_code == 422, strange


def test_map_endpoints_agree_with_the_passports(client):
    overview = client.get("/api/v1/passports").json()
    assert len(overview["units"]) == 14
    outlines = client.get("/api/v1/layers/geojson").json()["features"]
    assert {f["properties"]["code"] for f in outlines} == {u["unit"]["code"] for u in overview["units"]} - {REGION}
    notes = {u["unit"]["code"]: {(n["kind"], n["year"], n["year_to"]) for n in u["notes"]} for u in overview["units"]}
    assert (
        {("assumed_output", 2015, 2020), ("kiln_stopped", 2025, 2025), ("series_break", 2025, 2025)}
        <= notes[AMMC_DISTRICT]
        <= notes[REGION]
    )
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
    assert {y["year"]: y["t_per_mwh"] for y in overview["grid_factor"]} == dict.fromkeys(range(2015, 2024), 0.569) | {
        2024: 0.494,
        2025: 0.456,
    }


def test_a_plant_keeps_the_part_that_is_known(conn):
    run = new_run(conn, "plants")
    name = "Huaxin Cement Jizzakh"
    observe(conn, run, 100, plant=name, sector="ippu", subsector="cement_process", tier=2)
    observe(conn, run, None, plant=name, subsector="cement_fuel", gas="CO2e", co2e=(50, "AR5"), tier=2)
    observe(conn, run, None, plant=name, sector="ippu", subsector="lime_process", missing="not reported", tier=1)
    conn.row_factory = psycopg.rows.dict_row
    try:
        [plant] = point_sources(conn, "plants")
    finally:
        conn.row_factory = psycopg.rows.tuple_row
    assert plant["missing_reason"] is None
    assert [(y["year"], y["scope1_tco2e"], y["data_tier"]) for y in plant["years"]] == [(2025, 150, 2)]


def test_one_count_reads_the_same_whatever_order_the_districts_were_added_in():
    assert tidy(258899.99999999997) == tidy(258900.0) == 258900.0
