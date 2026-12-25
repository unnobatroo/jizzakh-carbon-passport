from math import hypot

import pytest

from etl.calc_engine import (
    C_TO_CO2,
    Estimate,
    allocate,
    annual_cropland_flux_tco2,
    forest_flux_tco2,
    orchard_flux_tco2,
    overlap_splice,
    point_source_series,
    surrogate_backcast,
)

PROXY = {y: Estimate(v, 30) for y, v in {2021: 80, 2022: 90, 2023: 100, 2024: 110}.items()}


def series(values, u=5):
    return {int(y): Estimate(v, u) for y, v in values.items()}


# --- invariant 4: overlap splicing


def test_single_year_splice_has_no_step_at_t0():
    out = overlap_splice(PROXY, {2024: Estimate(220, 10)})
    assert out[2024] == Estimate(220, 10)
    # The spliced proxy evaluated at t0 is the measurement, so the join adds no step of its own.
    assert out[2023].value * PROXY[2024].value / PROXY[2023].value == pytest.approx(220)
    assert [out[y].value for y in (2021, 2022, 2023)] == pytest.approx([160, 180, 200])
    assert out[2023].method == "spliced_overlap"


def test_single_year_splice_uncertainty_is_in_quadrature():
    out = overlap_splice(PROXY, {2024: Estimate(220, 10)})
    assert out[2021].uncertainty_pct == pytest.approx(hypot(10, 30, 30))


def test_more_overlap_narrows_the_band_unless_ratios_disagree():
    one = overlap_splice(PROXY, {2024: Estimate(220, 10)})[2021].uncertainty_pct
    agree = overlap_splice(PROXY, {2023: Estimate(200, 10), 2024: Estimate(220, 10)})
    disagree = overlap_splice(PROXY, {2023: Estimate(100, 10), 2024: Estimate(330, 10)})
    assert agree[2021].uncertainty_pct < one < disagree[2021].uncertainty_pct
    assert agree[2021].value == pytest.approx(160)
    assert disagree[2021].value == pytest.approx(80 * (1 + 3) / 2)


def test_splice_refuses_what_it_cannot_support():
    with pytest.raises(ValueError, match="no overlap"):
        overlap_splice(PROXY, {2025: Estimate(1, 1)})
    with pytest.raises(ValueError, match="positive"):
        overlap_splice(PROXY, {2024: Estimate(0, 1)})
    with pytest.raises(ValueError, match="comparable"):
        overlap_splice(PROXY, {2024: Estimate(220, 10)}, breaks=[2022])
    overlap_splice(PROXY, {2024: Estimate(220, 10)}, breaks=[2021])  # a break at the start is not crossed


# --- surrogate backcasting, on real data


def test_backcast_follows_the_driver(live):
    population = series(live["statistics"]["Zafarobod"]["population_thousand"], u=1)
    out = surrogate_backcast(2025, Estimate(1000, 10), population)
    assert out[2025] == Estimate(1000, 10)
    assert out[2015].value == pytest.approx(1000 * 41.5 / 50.0)
    assert out[2015].uncertainty_pct == pytest.approx(hypot(10, 1, 1))


def test_zomin_backcast_must_not_cross_the_boundary_change(live):
    population = series(live["statistics"]["Zomin"]["population_thousand"])
    with pytest.raises(ValueError, match="comparable"):
        surrogate_backcast(2025, Estimate(1000, 10), population, breaks=[2018])


def test_missing_driver_year_is_an_error():
    with pytest.raises(ValueError, match="positive"):
        surrogate_backcast(2024, Estimate(1, 1), {2024: Estimate(0, 0)})


def test_allocation_keeps_the_regional_total():
    out = allocate(Estimate(801_900, 5), {"a": 1.1, "b": 2.3, "c": 0}, 40)
    assert sum(e.value for e in out.values()) == pytest.approx(801_900)
    assert out["a"].uncertainty_pct == pytest.approx(hypot(5, 40))


# --- invariant 3: nothing before commissioning


def test_plant_is_zero_before_it_opened():
    out = point_source_series(range(2015, 2026), 2020, {2020: 2_000_000}, dict.fromkeys(range(2020, 2026), 0.9), Estimate(0.4, 7))
    assert all(out[y] == Estimate(0, 0) for y in range(2015, 2020))
    assert out[2020].value == pytest.approx(720_000)


def test_plant_after_closure_and_with_unknown_start():
    out = point_source_series([2021, 2022], 2020, {2020: 10}, {2021: 1}, Estimate(1, 0), decommissioning_year=2021)
    assert (out[2021].value, out[2022].value) == (10, 0)
    with pytest.raises(ValueError, match="commissioning year unknown"):
        point_source_series([2021], None, {}, {}, Estimate(1, 0))


# --- invariant 2 and land use


def test_annual_cropland_never_removes_co2():
    assert annual_cropland_flux_tco2(18_522) == 0


def test_annual_map_cannot_book_the_false_zomin_loss():
    with pytest.raises(ValueError, match="cannot confirm"):
        forest_flux_tco2(14_437, 0, 4_126, 63, "annual_land_cover_map")


def test_confirmed_loss_is_an_emission_and_growth_a_removal():
    assert forest_flux_tco2(100, 0, 10, 63, "hansen") == pytest.approx(10 * 63 * C_TO_CO2)
    assert forest_flux_tco2(100, 1, 0, 63, "hansen") == pytest.approx(-100 * C_TO_CO2)


def test_orchard_growth_clearing_and_maturity():
    grown = orchard_flux_tco2({2015: 0, 2016: 100, 2017: 100}, 2.1, 63)
    assert grown[2016] == 0
    assert grown[2017] == pytest.approx(-100 * 2.1 * C_TO_CO2)
    assert orchard_flux_tco2({2015: 100, 2016: 90}, 2.1, 63)[2016] == pytest.approx(10 * 63 * C_TO_CO2)
    # Over a full life, removals and the final clearing cancel out.
    life = {y: 100 for y in range(2001, 2041)} | {2000: 0, 2041: 0}
    assert sum(orchard_flux_tco2(life, 2.1, 63).values()) == pytest.approx(0, abs=1e-6)


def test_orchards_need_every_year():
    with pytest.raises(ValueError, match="every year"):
        orchard_flux_tco2({2015: 1, 2017: 1}, 2.1, 63)
