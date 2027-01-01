"""Factors and plants: loaded once, corrected by a new version, frozen by a published run."""

import pytest

from etl import cement
from etl import seed as seeds
from etl.seed import load_factors, seed
from tests.observations import HUAXIN_DISTRICT, new_run, observe


def test_a_national_factor_replaces_a_placeholder_without_code_changes(conn):
    assert load_factors(conn, 2025)["grid_electricity", "CO2"]["is_placeholder_default"]
    conn.execute(
        "INSERT INTO emission_factors (sector, activity_type, gas, value, unit, is_placeholder_default, source_ref, "
        "valid_from, version) VALUES ('stationary_energy', 'grid_electricity', 'CO2', 0.5, 't/MWh', false, 'test', 2024, 3)"
    )
    assert load_factors(conn, 2025)["grid_electricity", "CO2"]["value"] == 0.5
    assert load_factors(conn, 2023)["grid_electricity", "CO2"]["value"] == 0.569


def test_factors_reproduce_the_national_inventory(conn):
    """Uzbekistan inventory 1990-2022, year 2022: herds Tables 5.9 and 5.10, forest Tables 6.5 and 6.6."""
    f = load_factors(conn, 2022)
    for animal, thousand_head, published_ggco2e in (
        ("dairy_cattle", 382.40 + 4335.10, 8057.490),
        # The herd table's "other cattle" column is all cattle: only minus the cows does it give the published figure.
        ("other_cattle", 1034.46 + 12664.51 - (382.40 + 4335.10), 11819.601),
        ("sheep", 1925.85 + 17706.70, 2748.557),
        ("goats", 581.80 + 3072.05, 511.539),
        ("horses", 15.82 + 248.88, 133.407),
    ):
        assert thousand_head * f[f"enteric_{animal}", "CH4"]["value"] * 28 == pytest.approx(published_ggco2e, rel=1e-3)
    area_kha = {
        "juniper": 298.60,
        "other_mountain": 74.73,
        "poplar": 36.30,
        "other_valley": 24.68,
        "saxaul": 2793.9,
        "shrub": 240.62,
    }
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
    tco2 = (
        live["statistics"]["region"]["gas_mcm"]["2025"]
        * f["natural_gas_heat_content", None]["value"]
        * f["natural_gas", "CO2"]["value"]
    )
    assert tco2 == pytest.approx(live["statistics"]["region"]["gas_tco2_2025"], rel=1e-6)


def test_an_edited_plant_replaces_the_loaded_one_and_an_unknown_district_is_refused(conn, monkeypatch):
    real = seeds._read

    def edited(district):
        return lambda path: (
            [r | {"district": district} if r["name"] == cement.AMMC else r for r in real(path)]
            if "point_sources" in path
            else real(path)
        )

    monkeypatch.setattr(seeds, "_read", edited(HUAXIN_DISTRICT))
    seeds.seed(conn)
    assert (
        conn.execute(
            "SELECT code FROM spatial_units u JOIN point_sources p ON p.reporting_district_id = u.id WHERE p.name = %s",
            [cement.AMMC],
        ).fetchone()[0]
        == HUAXIN_DISTRICT
    )
    monkeypatch.setattr(seeds, "_read", edited("1708999"))
    with pytest.raises(ValueError, match="1708999"):
        seeds.seed(conn)


def test_a_plant_in_a_published_run_stays_in_its_district(conn, monkeypatch):
    real = seeds._read
    run_id = new_run(conn)
    observe(conn, run_id, 100, plant=cement.AMMC, sector="ippu", subsector="cement_process", gas="CO2")
    conn.execute("UPDATE inventory_runs SET is_published = true WHERE id = %s", [run_id])
    seeds.seed(conn)  # the same seeds change nothing
    monkeypatch.setattr(
        seeds,
        "_read",
        lambda path: (
            [r | {"district": HUAXIN_DISTRICT} if r["name"] == cement.AMMC else r for r in real(path)]
            if "point_sources" in path
            else real(path)
        ),
    )
    with pytest.raises(ValueError, match="totals are frozen"):
        seeds.seed(conn)
