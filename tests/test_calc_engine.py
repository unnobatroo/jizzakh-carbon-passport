from math import hypot, sqrt
from random import Random
from statistics import fmean, stdev

import pytest

from etl.calc_engine import (
    C_TO_CO2,
    Estimate,
    allocate,
    annual_cropland_flux_tco2,
    combine_pct,
    forest_flux_tco2,
    net_range_pct,
    orchard_flux_tco2,
    overlap_splice,
    point_source_series,
    surrogate_backcast,
)

PROXY = {2021: 80, 2022: 90, 2023: 100, 2024: 110}


def series(values):
    return {int(y): v for y, v in values.items()}


# --- invariant 4: overlap splicing


def test_single_year_splice_has_no_step_at_t0():
    out = overlap_splice(PROXY, {2024: Estimate(220, 10, 10)}, 5)
    assert out[2024] == Estimate(220, 10, 10)
    # The spliced proxy evaluated at t0 is the measurement, so the join adds no step of its own.
    assert out[2023].value * PROXY[2024] / PROXY[2023] == pytest.approx(220)
    assert [out[y].value for y in (2021, 2022, 2023)] == pytest.approx([160, 180, 200])
    assert out[2023].method == "spliced_overlap"


def test_bias_shared_by_all_proxy_years_cancels():
    """A proxy that is 30% too high in every year gives the same history, so that 30% must not widen the band."""
    measured = {2024: Estimate(220, 10, 10)}
    biased = {y: 1.3 * v for y, v in PROXY.items()}
    assert overlap_splice(biased, measured, 0)[2021].value == pytest.approx(
        overlap_splice(PROXY, measured, 0)[2021].value
    )
    assert overlap_splice(PROXY, measured, 0)[2021].high_pct == pytest.approx(10)


def test_splice_band_matches_a_simulation():
    """10% on the measurement, 30% shared proxy bias, 5% yearly noise (95% half-widths): 12.2%, not 44%."""
    rng, spread = Random(1), []

    def draw(pct):
        return 1 + rng.gauss(0, pct / 196)

    for _ in range(20_000):
        bias = draw(30)
        old, t0 = 80 * bias * draw(5), 110 * bias * draw(5)
        spread.append(220 * draw(10) * old / t0)
    band = overlap_splice(PROXY, {2024: Estimate(220, 10, 10)}, 5)[2021].high_pct
    assert band == pytest.approx(hypot(10, 5 * sqrt(2)))
    assert 196 * stdev(spread) / fmean(spread) == pytest.approx(band, rel=0.03)


def test_more_overlap_narrows_the_band_unless_ratios_disagree():
    one = overlap_splice(PROXY, {2024: Estimate(220, 10, 10)}, 5)[2021]
    agree = overlap_splice(PROXY, {2023: Estimate(200, 10, 10), 2024: Estimate(220, 10, 10)}, 5)[2021]
    disagree = overlap_splice(PROXY, {2023: Estimate(100, 10, 10), 2024: Estimate(330, 10, 10)}, 5)[2021]
    assert agree.high_pct < one.high_pct < disagree.high_pct
    assert agree.value == pytest.approx(160)
    assert disagree.value == pytest.approx(80 * (1 + 3) / 2)


def test_splice_refuses_what_it_cannot_support():
    with pytest.raises(ValueError, match="no overlap"):
        overlap_splice(PROXY, {2025: Estimate(1, 1, 1)}, 5)
    with pytest.raises(ValueError, match="positive"):
        overlap_splice(PROXY, {2024: Estimate(0, 1, 1)}, 5)
    with pytest.raises(ValueError, match="comparable"):
        overlap_splice(PROXY, {2024: Estimate(220, 10, 10)}, 5, breaks=[2022])
    overlap_splice(PROXY, {2024: Estimate(220, 10, 10)}, 5, breaks=[2021])  # a break at the start is not crossed


def test_skewed_ranges_stay_positive():
    low, high = combine_pct((70, 200), (50, 50), (90, 90))
    assert low == 100 and high == pytest.approx(hypot(200, 50, 90))


# --- surrogate backcasting, on real data


def test_backcast_follows_the_driver(live):
    population = series(live["statistics"]["Zafarobod"]["population_thousand"])
    out = surrogate_backcast(2025, Estimate(1000, 10, 20), population, 1)
    assert out[2025] == Estimate(1000, 10, 20)
    assert out[2015].value == pytest.approx(1000 * 41.5 / 50.0)
    assert (out[2015].low_pct, out[2015].high_pct) == pytest.approx((hypot(10, 1, 1), hypot(20, 1, 1)))


def test_zomin_backcast_must_not_cross_the_boundary_change(live):
    population = series(live["statistics"]["Zomin"]["population_thousand"])
    with pytest.raises(ValueError, match="comparable"):
        surrogate_backcast(2025, Estimate(1000, 10, 10), population, 1, breaks=[2018])


def test_missing_driver_year_is_an_error():
    with pytest.raises(ValueError, match="positive"):
        surrogate_backcast(2024, Estimate(1, 1, 1), {2024: 0}, 1)


def test_allocation_keeps_the_regional_total():
    assert sum(allocate(801_900, {"a": 1.1, "b": 2.3, "c": 0}).values()) == pytest.approx(801_900)


# --- invariant 3: nothing before commissioning


def test_plant_is_zero_before_it_opened():
    out = point_source_series(
        range(2015, 2026), 2020, {2020: 2_000_000}, dict.fromkeys(range(2020, 2026), 0.9), Estimate(0.4, 7, 7)
    )
    assert all(out[y] == Estimate(0, 0, 0) for y in range(2015, 2020))
    assert out[2020].value == pytest.approx(720_000)


def test_plant_after_closure_and_with_unknown_start():
    out = point_source_series([2021, 2022], 2020, {2020: 10}, {2021: 1}, Estimate(1, 0, 0), decommissioning_year=2021)
    assert (out[2021].value, out[2022].value) == (10, 0)
    with pytest.raises(ValueError, match="commissioning year unknown"):
        point_source_series([2021], None, {}, {}, Estimate(1, 0, 0))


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


def test_growth_and_clearing_that_cancel_keep_their_errors():
    low, high = net_range_pct(100, (75, 75), 101, (75, 75))
    assert low == high == pytest.approx(75 * hypot(100, 101))  # in percent of a net of 1
    assert net_range_pct(100, (10, 20), 0, (35, 80)) == (20, 10)  # more growth means a lower flux
    assert net_range_pct(0, (10, 20), 50, (35, 80)) == (35, 80)
    assert net_range_pct(0, (10, 20), 0, (35, 80)) == (0, 0)
    with pytest.raises(ValueError, match="cancel exactly"):
        net_range_pct(100, (75, 75), 100, (75, 75))
