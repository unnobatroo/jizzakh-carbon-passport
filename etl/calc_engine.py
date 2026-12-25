"""Inventory maths: splicing, backcasting, plants, allocation and land use.

Pure functions, no database. Uncertainty is always the half-width of the 95% range, in percent.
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
    uncertainty_pct: float
    method: str = "measured"  # a series_method of activity_observations


def _check_no_break(first: int, last: int, breaks: Collection[int]) -> None:
    """A break in year b means b and later years are not comparable with earlier ones."""
    if crossed := [b for b in breaks if first < b <= last]:
        raise ValueError(f"series is not comparable across {crossed}: rebuild it on constant boundaries first")


def overlap_splice(
    proxy: Mapping[int, Estimate], measured: Mapping[int, Estimate], breaks: Collection[int] = ()
) -> dict[int, Estimate]:
    """Scale the proxy onto the measured level (IPCC 2006 Vol. 1 Ch. 5, overlap method).

    R is the mean of measured / proxy over all shared years. With one shared year the joined series meets the
    measurement exactly. With several, any remaining step is part of R's uncertainty. Not for point sources,
    which follow capacity: use point_source_series.
    """
    overlap = sorted(proxy.keys() & measured.keys())
    if not overlap:
        raise ValueError("no overlap year: use surrogate_backcast")
    if any(proxy[y].value <= 0 or measured[y].value <= 0 for y in overlap):
        raise ValueError("overlap years need positive values in both series")
    _check_no_break(min(proxy), max(overlap), breaks)

    ratios = [measured[y].value / proxy[y].value for y in overlap]
    ratio, n = fmean(ratios), len(ratios)
    # Errors in the measurements are shared by every year. Proxy noise and scatter average out over the overlap,
    # so a single shared year gives the widest band.
    measured_u = fmean(measured[y].uncertainty_pct for y in overlap)
    proxy_u = fmean(proxy[y].uncertainty_pct for y in overlap) / sqrt(n)
    scatter_u = 100 * 1.96 * stdev(ratios) / ratio / sqrt(n) if n > 1 else 0.0
    ratio_u = hypot(measured_u, proxy_u, scatter_u)

    history = {
        y: Estimate(e.value * ratio, hypot(ratio_u, e.uncertainty_pct), "spliced_overlap")
        for y, e in proxy.items()
        if y < min(measured)
    }
    return dict(sorted((history | dict(measured)).items()))


def surrogate_backcast(
    anchor_year: int, anchor: Estimate, driver: Mapping[int, Estimate], breaks: Collection[int] = ()
) -> dict[int, Estimate]:
    """Carry one measured year along a physical driver such as population or herd size (surrogate method)."""
    if anchor_year not in driver or driver[anchor_year].value <= 0:
        raise ValueError(f"the driver needs a positive value in {anchor_year}")
    if any(e.value < 0 for e in driver.values()):
        raise ValueError("driver values cannot be negative")
    _check_no_break(min(driver), max(driver), breaks)
    base = driver[anchor_year]
    series = {
        y: Estimate(
            anchor.value * e.value / base.value,
            hypot(anchor.uncertainty_pct, e.uncertainty_pct, base.uncertainty_pct),
            "spliced_surrogate",
        )
        for y, e in driver.items()
    }
    return series | {anchor_year: anchor}


def allocate(total: Estimate, weights: Mapping[str, float], weight_uncertainty_pct: float) -> dict[str, Estimate]:
    """Share a regional total across districts. The shares add up to the total exactly."""
    weight_sum = sum(weights.values())
    if weight_sum <= 0 or min(weights.values()) < 0:
        raise ValueError("weights must be zero or more, and not all zero")
    u = hypot(total.uncertainty_pct, weight_uncertainty_pct)
    return {code: Estimate(total.value * w / weight_sum, u, total.method) for code, w in weights.items()}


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
            series[year] = Estimate(0.0, 0.0)
            continue
        if not (levels := [y for y in capacity if y <= year]):
            raise ValueError(f"no capacity recorded for {year}")
        output = capacity[max(levels)] * utilisation[year]
        series[year] = Estimate(output * tonnes_per_unit.value, tonnes_per_unit.uncertainty_pct, "spliced_surrogate")
    return series


def forest_flux_tco2(mask_ha: float, growth_tc_ha: float, loss_ha: float, stock_tc_ha: float, evidence: str) -> float:
    """Growth on a fixed forest mask (negative) plus confirmed loss of its standing stock (positive)."""
    if loss_ha and evidence not in LOSS_EVIDENCE:
        raise ValueError(f"'{evidence}' cannot confirm tree loss; needs one of {sorted(LOSS_EVIDENCE)}")
    if not 0 <= loss_ha <= mask_ha:
        raise ValueError("loss must lie between zero and the forest mask")
    return (loss_ha * stock_tc_ha - (mask_ha - loss_ha) * growth_tc_ha) * C_TO_CO2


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
