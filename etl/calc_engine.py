"""Inventory maths: splicing, backcasting, plants, allocation and land use.

Pure functions, no database. Uncertainty is two half-widths of the 95% range, in percent: how far the true value
may lie below and above. They differ for skewed factors such as soil N2O (0.01, range 0.003 to 0.03).
Years a method cannot support raise an error; nothing is filled in silently.
"""

from collections.abc import Collection, Mapping
from dataclasses import dataclass
from itertools import pairwise
from math import hypot, sqrt
from statistics import fmean, stdev

C_TO_CO2 = 44 / 12
N2O_N_TO_N2O = 44 / 28

# Evidence that may book a tree loss. Annual satellite classifications are left out on purpose:
# for Zomin they show 4,126 ha lost in one year, where Hansen finds 71 ha in 25 years.
LOSS_EVIDENCE = frozenset({"hansen", "field", "cadastre", "image_interpretation"})


@dataclass(frozen=True)
class Estimate:
    value: float
    low_pct: float
    high_pct: float
    method: str = "measured"  # a series_method of activity_observations


def combine_pct(*ranges: tuple[float, float]) -> tuple[float, float]:
    """Independent (low, high) ranges of a product, in quadrature. A positive quantity cannot fall by more than 100%."""
    return min(hypot(*(low for low, _ in ranges)), 100.0), hypot(*(high for _, high in ranges))


def net_range_pct(
    growth: float, growth_pct: tuple[float, float], released: float, released_pct: tuple[float, float]
) -> tuple[float, float]:
    """The (low, high) range of released - growth, in percent of its size. Both are given as positive amounts.

    Their errors add in tonnes. A percentage of the net alone would shrink to nothing in a year when the two cancel.
    """
    if not (net := abs(released - growth)):
        if released:
            raise ValueError("growth and clearing cancel exactly: a percentage of zero cannot hold their errors")
        return 0.0, 0.0
    low = hypot(growth * growth_pct[1], released * released_pct[0])
    high = hypot(growth * growth_pct[0], released * released_pct[1])
    return low / net, high / net


def _check_no_break(first: int, last: int, breaks: Collection[int]) -> None:
    """A break in year b means b and later years are not comparable with earlier ones."""
    if crossed := [b for b in breaks if first < b <= last]:
        raise ValueError(f"series is not comparable across {crossed}: rebuild it on constant boundaries first")


def overlap_splice(
    proxy: Mapping[int, float], measured: Mapping[int, Estimate], proxy_noise_pct: float, breaks: Collection[int] = ()
) -> dict[int, Estimate]:
    """Scale the proxy onto the measured level (IPCC 2006 Vol. 1 Ch. 5, overlap method).

    R is the mean of measured / proxy over all shared years. With one shared year the joined series meets the
    measurement exactly. With several, any remaining step is part of R's uncertainty. Not for point sources,
    which follow capacity: use point_source_series.

    `proxy_noise_pct` is only the part of the proxy's error that differs from year to year. An error shared by all
    its years, such as a wrong factor, cancels in proxy(t) / proxy(t0), so it must not be counted here.
    """
    overlap = sorted(proxy.keys() & measured.keys())
    if not overlap:
        raise ValueError("no overlap year: use surrogate_backcast")
    if any(proxy[y] <= 0 or measured[y].value <= 0 for y in overlap):
        raise ValueError("overlap years need positive values in both series")
    _check_no_break(min(proxy), max(overlap), breaks)

    ratios = [measured[y].value / proxy[y] for y in overlap]
    ratio, n = fmean(ratios), len(ratios)
    # Measurement errors are taken as shared by all years. Noise enters once for the year itself and, averaged over
    # the overlap, once for R.
    noise = proxy_noise_pct * sqrt(1 + 1 / n)
    scatter = 100 * 1.96 * stdev(ratios) / ratio / sqrt(n) if n > 1 else 0.0
    level = fmean(measured[y].low_pct for y in overlap), fmean(measured[y].high_pct for y in overlap)
    low, high = combine_pct(level, (noise, noise), (scatter, scatter))

    history = {y: Estimate(v * ratio, low, high, "spliced_overlap") for y, v in proxy.items() if y < min(measured)}
    return dict(sorted((history | dict(measured)).items()))


def surrogate_backcast(
    anchor_year: int,
    anchor: Estimate,
    driver: Mapping[int, float],
    driver_noise_pct: float,
    breaks: Collection[int] = (),
) -> dict[int, Estimate]:
    """Carry one measured year along a physical driver such as population or herd size (surrogate method).

    As in overlap_splice, only the driver's year-to-year error counts, once for each of the two years compared.
    """
    if driver.get(anchor_year, 0) <= 0:
        raise ValueError(f"the driver needs a positive value in {anchor_year}")
    if min(driver.values()) < 0:
        raise ValueError("driver values cannot be negative")
    _check_no_break(min(driver), max(driver), breaks)
    noise = driver_noise_pct * sqrt(2)
    low, high = combine_pct((anchor.low_pct, anchor.high_pct), (noise, noise))
    series = {
        y: Estimate(anchor.value * v / driver[anchor_year], low, high, "spliced_surrogate") for y, v in driver.items()
    }
    return series | {anchor_year: anchor}


def allocate(total: float, weights: Mapping[str, float]) -> dict[str, float]:
    """Share a regional total across districts. The shares add up to the total."""
    weight_sum = sum(weights.values())
    if weight_sum <= 0 or min(weights.values()) < 0:
        raise ValueError("weights must be zero or more, and not all zero")
    return {code: total * w / weight_sum for code, w in weights.items()}


def point_source_series(
    years: Collection[int],
    commissioning_year: int | None,
    capacity: Mapping[int, float],
    utilisation: Mapping[int, float],
    tonnes_per_unit: Estimate,
    decommissioning_year: int | None = None,
) -> dict[int, Estimate]:
    """Capacity x utilisation x factor, and exactly zero outside the plant's working life.

    `capacity` holds the first year of each capacity level.
    """
    if commissioning_year is None:
        raise ValueError("commissioning year unknown: the plant cannot be backcast")
    series = {}
    for year in years:
        if year < commissioning_year or (decommissioning_year is not None and year > decommissioning_year):
            series[year] = Estimate(0.0, 0.0, 0.0)
            continue
        if not (levels := [y for y in capacity if y <= year]):
            raise ValueError(f"no capacity recorded for {year}")
        output = capacity[max(levels)] * utilisation[year]
        series[year] = Estimate(
            output * tonnes_per_unit.value, tonnes_per_unit.low_pct, tonnes_per_unit.high_pct, "spliced_surrogate"
        )
    return series


def forest_flux_tco2(
    standing_ha: float, growth_tc_ha: float, loss_ha: float, stock_tc_ha: float, evidence: str
) -> float:
    """Growth of the forest standing on 1 January (negative) plus confirmed loss of its standing stock (positive)."""
    if loss_ha and evidence not in LOSS_EVIDENCE:
        raise ValueError(f"'{evidence}' cannot confirm tree loss; needs one of {sorted(LOSS_EVIDENCE)}")
    if not 0 <= loss_ha <= standing_ha:
        raise ValueError("loss must lie between zero and the standing forest")
    return (loss_ha * stock_tc_ha - (standing_ha - loss_ha) * growth_tc_ha) * C_TO_CO2


def orchard_flux_tco2(area_ha: Mapping[int, float], growth_tc_ha: float, mature_stock_tc_ha: float) -> dict[int, float]:
    """Yearly flux from official orchard area, following each planting until it matures.

    Orchards standing in the first year count as mature: no growth, full stock. Clearing takes the oldest first.
    Both choices lean towards more emissions. New orchards start growing the year after planting.
    """
    years = sorted(area_ha)
    if years != list(range(years[0], years[-1] + 1)):
        raise ValueError("orchard areas need every year in the range")
    if min(area_ha.values()) < 0:
        raise ValueError("areas cannot be negative")
    plantings = [[area_ha[years[0]], mature_stock_tc_ha]]  # [hectares, tC per hectare], oldest first
    flux = {}
    for previous, year in pairwise(years):
        change_tc = 0.0
        cleared = max(area_ha[previous] - area_ha[year], 0.0)
        while cleared > 0 and plantings:
            taken = min(cleared, plantings[0][0])
            change_tc -= taken * plantings[0][1]
            plantings[0][0] -= taken
            cleared -= taken
            if plantings[0][0] <= 0:
                plantings.pop(0)
        for planting in plantings:
            growth = min(growth_tc_ha, mature_stock_tc_ha - planting[1])
            planting[1] += growth
            change_tc += planting[0] * growth
        if (planted := area_ha[year] - area_ha[previous]) > 0:
            plantings.append([planted, 0.0])
        flux[year] = -change_tc * C_TO_CO2
    return flux


def annual_cropland_flux_tco2(crop_ha: float) -> float:
    """Always zero: annual crops release after harvest what they took up in spring. N2O is counted in agriculture."""
    return 0.0
