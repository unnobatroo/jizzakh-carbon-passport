"""How each figure of a run is worked out, step by step, from the numbers the sources print.

The API shows these steps and the workbook turns them into formulas, so a reader can redo any figure by hand. They are
written apart from etl/run.py on purpose: tests check that both give the same tonnes for every row.
"""

import csv
import io
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from functools import cache
from math import isclose
from typing import Literal

from etl import cement, land_cover, siat, snapshots
from etl.calc_engine import C_TO_CO2, N2O_N_TO_N2O
from etl.shares import NATIONAL_FILE, YEARS, national

LAST_NATIONAL_YEAR = 2022
ORCHARDS_FROM = 2010
Factors = Mapping[tuple[str, str | None], dict]


@dataclass(frozen=True)
class Step:
    """One number and what to do with the result so far, starting from 1."""
    op: Literal["x", "/", "+", "-", "min"]
    name: str
    value: float
    unit: str
    year: int
    file: str | None = None  # a source file in data/snapshots
    source_ref: str | None = None  # for a factor: where it is printed
    is_default: bool = False  # an IPCC default that waits for a national value


@dataclass(frozen=True)
class Working:
    """`quantity` makes the amount that is counted; empty when a file states it. `rate` makes tonnes from one unit of it; empty when the
    row has a plain factor. Tonnes = quantity x the district's share x rate. For forest the quantity is carbon, not area."""
    quantity: list[Step]
    rate: list[Step]
    is_co2e: bool = False  # the rate already holds the warming effect


def result(steps: Iterable[Step]) -> float:
    start = 1.0
    for s in steps:
        start = {"x": lambda a, b: a * b, "/": lambda a, b: a / b, "+": lambda a, b: a + b, "-": lambda a, b: a - b, "min": min}[s.op](start, s.value)
    return start


SHARES = {"share_of_year", "young_share", "clinker_ratio"}


def is_part(steps: list[Step], i: int) -> bool:
    """Whether step i is taken away from a whole. Carbon may be lost faster than it grows, but there are no fewer than zero animals or hectares."""
    return i < len(steps) and steps[i].op == "-" and not steps[i].unit.startswith("tC")


def limits(steps: list[Step], i: int) -> tuple[float, float]:
    """What a reader may change a step to: ten times the number at most, a share up to the whole, and never a division by zero. The site has the same in web/src/rows.ts."""
    s = steps[i]
    low, high = sorted((s.value / 10 if s.op == "/" else 0, 1 if s.name in SHARES else 10 * s.value))
    return low, high


def still_give(w: Working, subsector: str, activity: float, region_activity: float | None, tco2e: float, gwp: float | None) -> bool:
    """Whether the steps give a stored figure. They use the newest factors and files, and an older run may rest on others."""
    def same(a, b): return isclose(a, b, rel_tol=1e-6, abs_tol=1e-3)
    if subsector == "forest":  # its quantity is carbon, not the area that is stored
        activity = result(w.quantity)
    elif w.quantity and not same(result(w.quantity), activity if region_activity is None else region_activity):
        return False
    return not w.rate or same(activity * result(w.rate) * (1 if w.is_co2e else gwp or 1), tco2e)


@cache
def _inputs() -> tuple[dict[str, siat.Table], dict[str, dict[int, float]], dict, dict[tuple[str, int], dict]]:
    history = {(r["plant"], int(r["year"])): r for r in csv.DictReader(io.StringIO(snapshots.read(cement.HISTORY).decode()))}
    return {name: siat.load(name) for name in siat.TABLES}, national(), cement.survey(), history


@cache
def _kilns(*factors: float) -> list[cement.Source]:
    """The grid factor is the one of the year asked about, so only that year's electricity may be read."""
    heat, gas, grid = factors
    return cement.load(YEARS, heat, gas, dict.fromkeys(YEARS, grid))


def _nearest(series: Mapping[int, float], year: int) -> int:
    return min(series, key=lambda y: (abs(y - year), y))


def working(factors: Factors, subsector: str, gas: str, year: int, district: str | None = None, plant: str | None = None) -> Working | None:
    """The steps for one row, with the factors of its year. None when the source prints the figure and nothing is worked out."""
    tables, nat, survey, history = _inputs()
    kilns = _kilns(*(factors[key]["value"] for key in (("natural_gas_heat_content", None), ("natural_gas", "CO2"), ("grid_electricity", "CO2"))))

    def printed(activity, species=None): return {"source_ref": factors[activity, species]["source_ref"], "is_default": factors[activity, species]["is_placeholder_default"]}

    def factor(op, name, activity, species=None):
        row = factors[activity, species]
        return Step(op, name, row["value"], row["unit"], year, **printed(activity, species))

    def stat(op, name, table, unit, where="region", scale=1.0, at=year):
        series = getattr(tables[table], where)
        at = _nearest(series, at)
        return Step(op, name, series[at] * scale, unit, at, file=siat.file_name(table))

    at = min(year, LAST_NATIONAL_YEAR)

    def country(op, name, column, unit):
        return Step(op, name, nat[column][at] * 1000, unit, at, file=NATIONAL_FILE)

    if plant:
        if plant not in survey:  # a solar plant: zero by nature
            return None
        return _plant(factor, stat, subsector, year, plant, survey[plant], history.get((plant, year)))
    if subsector in ("natural_gas", "gas_distribution_leaks"):
        kiln_gas = sum(k.gas_mcm for k in kilns if k.year == year)
        quantity = [stat("x", "gas_released", "gas", "mln_m3")]
        if kiln_gas:
            quantity.append(Step("-", "kiln_gas", kiln_gas, "mln_m3", year))
        if subsector == "natural_gas":
            quantity.append(factor("x", "heat_content", "natural_gas_heat_content"))
        return Working(quantity, [])
    if subsector == "lpg":
        return Working([stat("x", "lpg_supplied", "lpg", "t"), factor("x", "heat_content", "lpg_heat_content")], [])
    if subsector == "grid_electricity":
        quantity = [stat("x", "electricity_supplied", "electricity", "MWh", scale=1000)]
        if (used := quantity[0].year) != year:  # SIAT starts a year late: carried back by population
            quantity += [stat("x", "residents", "population", "people", scale=1000), stat("/", "residents", "population", "people", scale=1000, at=used)]
        kiln_mwh = sum(k.co2_t for k in kilns if k.year == year and k.scope == "scope_2") / factors["grid_electricity", "CO2"]["value"]
        return Working([*quantity, Step("-", "plant_electricity", kiln_mwh, "MWh", year)], [])
    if subsector == "road":
        return Working([], [country("x", "national_road", "road_ggco2e", "t CO2e"), stat("/", "national_cars", "cars", "private cars", "country", at=at)], True)
    if subsector.startswith("household"):
        name = "national_landfill" if subsector == "household_landfill" else f"national_wastewater_{gas.lower()}"
        column = f"{subsector}_{gas.lower()}_ggco2e"
        return Working([], [country("x", name, column, "t CO2e"), stat("/", "national_people", "population", "people", "country", 1000, at)], True)
    if subsector == "fertiliser":
        return Working(
            [country("x", "national_nitrogen", "fertiliser_n_kt", "t N"), stat("/", "national_irrigated", "irrigated_sown", "ha", "country", at=at),
             stat("x", "irrigated", "irrigated_sown", "ha")],
            [factor("x", "nitrogen_to_air", "managed_soils_direct", "N2O"), Step("x", "n_to_n2o", N2O_N_TO_N2O, "", year),
             Step("x", "with_indirect", 1 + factors["soils_indirect_ratio", "N2O"]["value"], "", year, **printed("soils_indirect_ratio", "N2O"))])
    if subsector.startswith("manure_on_soils_"):
        animal = subsector.removeprefix("manure_on_soils_")
        stored = factors[f"manure_{animal}", "N2O"]["value"] * factors["manure_indirect_ratio", "N2O"]["value"]
        return Working(_herd(stat, animal), [
            factor("x", "nitrogen_excreted", f"nitrogen_excretion_{animal}"), factor("x", "manure_nitrogen_to_air", "manure_on_soils", "N2O"),
            Step("x", "with_indirect", 1 + factors["soils_indirect_ratio", "N2O"]["value"], "", year, **printed("soils_indirect_ratio", "N2O")),
            Step("+", "indirect_from_storage", stored, "t/head/yr", year, **printed("manure_indirect_ratio", "N2O"))])
    if subsector.startswith(("enteric_", "manure_")):
        return Working(_herd(stat, subsector.split("_", 1)[1]), [])
    if subsector == "orchards":
        return _orchards(factor, tables["orchards"].region, year)
    if subsector == "forest":
        woods = [row for code, row in land_cover.forest().items() if district in (None, code)]
        lost = sum(row[f"loss_{year}"] for row in woods)
        hectares = {"unit": "ha", "year": year, "file": land_cover.FOREST_FILE}
        steps = [Step("x", "forest", sum(land_cover.standing(row, year) for row in woods), **hectares), Step("-", "forest_lost", lost, **hectares),
                 factor("x", "forest_growth", "forest_growth_juniper")]
        if lost:
            stock = factor("-", "carbon_released", "forest_stock_juniper")
            steps.append(replace(stock, value=lost * stock.value, unit="tC"))
        return Working(steps, [Step("x", "carbon_to_co2", -C_TO_CO2, "", year)])
    return None


def _herd(stat, animal: str) -> list[Step]:
    if animal != "other_cattle":
        return []
    return [stat("x", "all_cattle", "cattle", "head", scale=1000), stat("-", "cows", "cows", "head", scale=1000)]


def _orchards(factor, area: Mapping[int, float], year: int) -> Working:
    """Orchards standing in 2010 are mature. Later plantings grow; a net fall clears the oldest first, at full stock."""
    def at(y): return area[_nearest(area, y)]
    standing = at(ORCHARDS_FROM)
    young = 0.0
    for y in range(ORCHARDS_FROM + 1, year):
        change = at(y) - at(y - 1)
        if change < 0:
            standing += change
        else:
            young += change
    cleared = max(at(year - 1) - at(year), 0.0)
    if standing - cleared < 0:
        raise ValueError("clearing has reached the young orchards: follow each planting by age here too")
    total = at(year)
    steps = [Step("x", "young_share", young / total, "share", year, file=siat.file_name("orchards")), factor("x", "orchard_growth", "orchard_growth")]
    if cleared:
        stock = factor("-", "orchards_cleared", "orchard_mature_stock")
        steps.append(replace(stock, value=cleared * stock.value / total))
    return Working([], [*steps, Step("x", "carbon_to_co2", -C_TO_CO2, "", year)])


def _plant(factor, stat, subsector: str, year: int, plant: str, p: Mapping[str, float], row: Mapping[str, str] | None) -> Working | None:
    in_survey = year == cement.SURVEY_YEAR
    if row is None and not in_survey or in_survey and subsector != "cement_electricity":
        return None
    default = cement.DEFAULT_SOURCE
    def surveyed(op, name, value, unit): return Step(op, name, value, unit, cement.SURVEY_YEAR, file=cement.SURVEY)
    # The survey turned electricity into CO2 with one factor. It is taken out again, and the year's own factor goes in.
    power = [surveyed("x", "surveyed_cement_electricity", p["electricity_kt"] * 1000, "t CO2"),
             Step("/", "survey_grid_factor", cement.SURVEY_GRID, "t/MWh", cement.SURVEY_YEAR, source_ref=cement.GRID_SOURCE),
             surveyed("/", "surveyed_cement", p["cement_kt"] * 1000, "t cement"), factor("x", "grid_factor", "grid_electricity", "CO2")]
    if in_survey:
        return Working([surveyed("x", "surveyed_cement", p["cement_kt"] * 1000, "t cement")], power)
    if plant != cement.AMMC:
        quantity = [surveyed("x", "surveyed_cement", p["cement_kt"] * 1000, "t cement")]
        if plant == cement.HUAXIN:
            quantity += [stat("x", "national_cement", "cement", "thousand t", "country"),
                         stat("/", "national_cement", "cement", "thousand t", "country", at=cement.SURVEY_YEAR)]
        if result(quantity) > (capacity := p["capacity_kt"] * 1000):
            quantity.append(surveyed("min", "capacity", capacity, "t cement"))
        if (share := float(row["share_of_year"])) != 1:
            quantity.append(Step("x", "share_of_year", share, "share", year, file=cement.HISTORY))
        ratio, kcal = surveyed("x", "clinker_ratio", p["clinker_ratio"], "t/t"), p.get("kcal_per_kg_clinker", cement.KCAL_PER_KG)
        rate = power if subsector == "cement_electricity" else [
            surveyed("x", f"surveyed_{subsector}", p[{"cement_process": "process_kt", "cement_fuel": "fuel_kt"}[subsector]] * 1000, "t CO2"),
            surveyed("/", "surveyed_cement", p["cement_kt"] * 1000, "t cement")]
    else:
        quantity = []
        ratio, kcal = Step("x", "clinker_ratio", cement.CLINKER_RATIO, "t/t", cement.SURVEY_YEAR, source_ref=default), cement.KCAL_PER_KG
        if subsector == "cement_process":
            rate = [ratio, Step("x", "process_per_clinker", cement.PROCESS_T_PER_T, "t/t", cement.SURVEY_YEAR, source_ref=default)]
        else:
            rate = [Step("x", "power_per_cement", cement.KWH_PER_T / 1000, "MWh/t", cement.SURVEY_YEAR, source_ref=default), factor("x", "grid_factor", "grid_electricity", "CO2")]
    if subsector == "cement_fuel" and row["fuel"] == "gas":
        heat = Step("x", "heat_per_clinker", kcal * 4.184 / 1e6, "TJ/t", cement.SURVEY_YEAR, **({"source_ref": default} if plant == cement.AMMC else {"file": cement.SURVEY}))
        rate = [ratio, heat, factor("x", "gas_factor", "natural_gas", "CO2")]
    return Working(quantity, rate)
