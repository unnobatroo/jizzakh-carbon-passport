"""How each figure of a run is worked out, step by step, from the numbers the sources print.

The API shows these steps and the workbook turns them into formulas, so a reader can redo any figure by hand. They are
written apart from etl/sectors.py on purpose: tests check that both give the same tonnes for every row.
"""

import operator
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, replace
from functools import cache
from math import isclose
from typing import Literal

from etl import cement, land_cover, siat
from etl.calc_engine import C_TO_CO2, N2O_N_TO_N2O
from etl.shares import NATIONAL_FILE, YEARS, national

LAST_NATIONAL_YEAR = 2022
ORCHARDS_FROM = 2010
Factors = Mapping[tuple[str, str | None], dict]
Op = Literal["x", "/", "+", "-", "min"]


@dataclass(frozen=True)
class Step:
    """One number and what to do with the result so far, starting from 1."""

    op: Op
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


APPLY = {"x": operator.mul, "/": operator.truediv, "+": operator.add, "-": operator.sub, "min": min}


def result(steps: Iterable[Step]) -> float:
    total = 1.0
    for step in steps:
        total = APPLY[step.op](total, step.value)
    return total


SHARES = {"share_of_year", "young_share", "clinker_ratio"}


def is_part(steps: list[Step], i: int) -> bool:
    """Whether step i is taken away from a whole. Carbon may be lost faster than it grows, but there are no fewer than zero animals or hectares."""
    return i < len(steps) and steps[i].op == "-" and not steps[i].unit.startswith("tC")


def limits(steps: list[Step], i: int) -> tuple[float, float]:
    """What a reader may change a step to: ten times the number at most, a share up to the whole, and never a division by zero. The site has the same in web/src/rows.ts."""
    s = steps[i]
    low, high = sorted((s.value / 10 if s.op == "/" else 0, 1 if s.name in SHARES else 10 * s.value))
    return low, high


def still_give(
    w: Working, subsector: str, activity: float, region_activity: float | None, tco2e: float, gwp: float | None
) -> bool:
    """Whether the steps give a stored figure. They use the newest factors and files, and an older run may rest on others."""

    def same(a, b):
        return isclose(a, b, rel_tol=1e-6, abs_tol=1e-3)

    if subsector == "forest":  # its quantity is carbon, not the area that is stored
        activity = result(w.quantity)
    elif w.quantity and not same(result(w.quantity), activity if region_activity is None else region_activity):
        return False
    return not w.rate or same(activity * result(w.rate) * (1 if w.is_co2e else gwp or 1), tco2e)


@cache
def _tables() -> dict[str, siat.Table]:
    return {name: siat.load(name) for name in siat.TABLES}


@cache
def _national() -> dict[str, dict[int, float]]:
    return national()


@cache
def _plants() -> tuple[dict[str, dict[str, float]], dict[tuple[str, int], dict[str, str]]]:
    return cement.survey(), cement.history()


@cache
def _kilns(heat: float, gas: float, grid: float) -> list[cement.Source]:
    """The grid factor is the one of the year asked about, so only that year's electricity may be read."""
    return cement.load(YEARS, heat, gas, dict.fromkeys(YEARS, grid))


def _nearest(series: Mapping[int, float], year: int) -> int:
    return min(series, key=lambda y: (abs(y - year), y))


@dataclass(frozen=True)
class _Year:
    """Writes steps for one year: each method looks a number up and keeps where it is printed."""

    factors: Factors
    year: int

    def value(self, activity: str, gas: str | None = None) -> float:
        return self.factors[activity, gas]["value"]

    def factor(self, op: Op, name: str, activity: str, gas: str | None = None) -> Step:
        return self.from_factor(op, name, self.value(activity, gas), self.factors[activity, gas]["unit"], activity, gas)

    def from_factor(self, op: Op, name: str, value: float, unit: str, activity: str, gas: str | None = None) -> Step:
        """A number worked out from a factor. It keeps the factor's source."""
        row = self.factors[activity, gas]
        return Step(
            op, name, value, unit, self.year, source_ref=row["source_ref"], is_default=row["is_placeholder_default"]
        )

    def constant(self, op: Op, name: str, value: float, unit: str = "", file: str | None = None) -> Step:
        return Step(op, name, value, unit, self.year, file=file)

    def statistic(
        self,
        op: Op,
        name: str,
        table: str,
        unit: str,
        where: Literal["region", "country"] = "region",
        scale: float = 1.0,
        year: int | None = None,
    ) -> Step:
        """A SIAT figure of the year, or of the nearest one published."""
        series = _tables()[table].country if where == "country" else _tables()[table].region
        found = _nearest(series, year or self.year)
        return Step(op, name, series[found] * scale, unit, found, file=siat.file_name(table))

    @property
    def national_year(self) -> int:
        return min(self.year, LAST_NATIONAL_YEAR)

    def national(self, name: str, column: str, unit: str) -> Step:
        value = _national()[column][self.national_year] * 1000
        return Step("x", name, value, unit, self.national_year, file=NATIONAL_FILE)

    def kilns(self) -> list[cement.Source]:
        rates = (("natural_gas_heat_content", None), ("natural_gas", "CO2"), ("grid_electricity", "CO2"))
        return [k for k in _kilns(*(self.value(*rate) for rate in rates)) if k.year == self.year]

    def with_indirect(self) -> Step:
        ratio = ("soils_indirect_ratio", "N2O")
        return self.from_factor("x", "with_indirect", 1 + self.value(*ratio), "", *ratio)


def working(
    factors: Factors, subsector: str, gas: str, year: int, district: str | None = None, plant: str | None = None
) -> Working | None:
    """The steps for one row, with the factors of its year. None when the source prints the figure and nothing is worked out."""
    y = _Year(factors, year)
    if plant:
        return _plant(y, subsector, plant)
    match subsector:
        case "natural_gas" | "gas_distribution_leaks":
            return _gas(y, subsector)
        case "lpg":
            supplied = y.statistic("x", "lpg_supplied", "lpg", "t")
            return Working([supplied, y.factor("x", "heat_content", "lpg_heat_content")], [])
        case "grid_electricity":
            return _electricity(y)
        case "road":
            cars = y.statistic("/", "national_cars", "cars", "private cars", "country", year=y.national_year)
            return Working([], [y.national("national_road", "road_ggco2e", "t CO2e"), cars], is_co2e=True)
        case "household_landfill" | "household_wastewater":
            return _household(y, subsector, gas)
        case "fertiliser":
            return _fertiliser(y)
        case "orchards":
            return _orchards(y)
        case "forest":
            return _forest(y, district)
    if subsector.startswith("manure_on_soils_"):
        return _manure_on_soils(y, subsector.removeprefix("manure_on_soils_"))
    if subsector.startswith(("enteric_", "manure_")):
        return Working(_herd(y, subsector.split("_", 1)[1]), [])
    return None


def _gas(y: _Year, subsector: str) -> Working:
    quantity = [y.statistic("x", "gas_released", "gas", "mln_m3")]
    if kiln_gas := sum(k.gas_mcm for k in y.kilns()):
        quantity.append(y.constant("-", "kiln_gas", kiln_gas, "mln_m3"))
    if subsector == "natural_gas":
        quantity.append(y.factor("x", "heat_content", "natural_gas_heat_content"))
    return Working(quantity, [])


def _electricity(y: _Year) -> Working:
    quantity = [y.statistic("x", "electricity_supplied", "electricity", "MWh", scale=1000)]
    if (used := quantity[0].year) != y.year:  # SIAT starts a year late: carried back by population
        quantity += [
            y.statistic("x", "residents", "population", "people", scale=1000),
            y.statistic("/", "residents", "population", "people", scale=1000, year=used),
        ]
    plants_t = sum(k.co2_t for k in y.kilns() if k.scope == "scope_2")
    plants_mwh = plants_t / y.value("grid_electricity", "CO2")
    return Working([*quantity, y.constant("-", "plant_electricity", plants_mwh, "MWh")], [])


def _household(y: _Year, subsector: str, gas: str) -> Working:
    name = "national_landfill" if subsector == "household_landfill" else f"national_wastewater_{gas.lower()}"
    emitted = y.national(name, f"{subsector}_{gas.lower()}_ggco2e", "t CO2e")
    people = y.statistic("/", "national_people", "population", "people", "country", 1000, y.national_year)
    return Working([], [emitted, people], is_co2e=True)


def _fertiliser(y: _Year) -> Working:
    return Working(
        [
            y.national("national_nitrogen", "fertiliser_n_kt", "t N"),
            y.statistic("/", "national_irrigated", "irrigated_sown", "ha", "country", year=y.national_year),
            y.statistic("x", "irrigated", "irrigated_sown", "ha"),
        ],
        [
            y.factor("x", "nitrogen_to_air", "managed_soils_direct", "N2O"),
            y.constant("x", "n_to_n2o", N2O_N_TO_N2O),
            y.with_indirect(),
        ],
    )


def _herd(y: _Year, animal: str) -> list[Step]:
    if animal != "other_cattle":
        return []
    return [
        y.statistic("x", "all_cattle", "cattle", "head", scale=1000),
        y.statistic("-", "cows", "cows", "head", scale=1000),
    ]


def _manure_on_soils(y: _Year, animal: str) -> Working:
    stored = y.value(f"manure_{animal}", "N2O") * y.value("manure_indirect_ratio", "N2O")
    return Working(
        _herd(y, animal),
        [
            y.factor("x", "nitrogen_excreted", f"nitrogen_excretion_{animal}"),
            y.factor("x", "manure_nitrogen_to_air", "manure_on_soils", "N2O"),
            y.with_indirect(),
            y.from_factor("+", "indirect_from_storage", stored, "t/head/yr", "manure_indirect_ratio", "N2O"),
        ],
    )


def _forest(y: _Year, district: str | None) -> Working:
    woods = [row for code, row in land_cover.forest().items() if district in (None, code)]
    standing = sum(land_cover.standing(row, y.year) for row in woods)
    lost = sum(row[f"loss_{y.year}"] for row in woods)
    steps = [
        y.constant("x", "forest", standing, "ha", land_cover.FOREST_FILE),
        y.constant("-", "forest_lost", lost, "ha", land_cover.FOREST_FILE),
        y.factor("x", "forest_growth", "forest_growth_juniper"),
    ]
    if lost:
        released = lost * y.value("forest_stock_juniper")
        steps.append(y.from_factor("-", "carbon_released", released, "tC", "forest_stock_juniper"))
    return Working(steps, [y.constant("x", "carbon_to_co2", -C_TO_CO2)])


def _orchards(y: _Year) -> Working:
    """Orchards standing in 2010 are mature. Later plantings grow; a net fall clears the oldest first, at full stock."""
    area = siat.held(_tables()["orchards"].region)
    mature, young = area(ORCHARDS_FROM), 0.0
    for year in range(ORCHARDS_FROM + 1, y.year):
        change = area(year) - area(year - 1)
        if change < 0:
            mature += change
        else:
            young += change
    cleared = max(area(y.year - 1) - area(y.year), 0.0)
    if mature - cleared < 0:
        raise ValueError("clearing has reached the young orchards: follow each planting by age here too")
    total = area(y.year)
    steps = [
        y.constant("x", "young_share", young / total, "share", siat.file_name("orchards")),
        y.factor("x", "orchard_growth", "orchard_growth"),
    ]
    if cleared:
        stock = y.factor("-", "orchards_cleared", "orchard_mature_stock")
        steps.append(replace(stock, value=cleared * stock.value / total))
    return Working([], [*steps, y.constant("x", "carbon_to_co2", -C_TO_CO2)])


def _surveyed(op: Op, name: str, value: float, unit: str) -> Step:
    return Step(op, name, value, unit, cement.SURVEY_YEAR, file=cement.SURVEY)


def _survey_default(op: Op, name: str, value: float, unit: str) -> Step:
    return Step(op, name, value, unit, cement.SURVEY_YEAR, source_ref=cement.DEFAULT_SOURCE)


def _plant(y: _Year, subsector: str, plant: str) -> Working | None:
    survey, history = _plants()
    if plant not in survey:  # a solar plant: zero by nature
        return None
    p, row = survey[plant], history.get((plant, y.year))
    cement_t = _surveyed("x", "surveyed_cement", p["cement_kt"] * 1000, "t cement")
    if y.year == cement.SURVEY_YEAR:
        return Working([cement_t], _surveyed_power(y, p)) if subsector == "cement_electricity" else None
    if row is None:
        return None
    if subsector == "cement_fuel" and row["fuel"] == "gas":
        rate = _kiln_gas(y, plant, p)
    elif plant == cement.AMMC:
        rate = _default_rate(y, subsector)
    elif subsector == "cement_electricity":
        rate = _surveyed_power(y, p)
    else:
        column = {"cement_process": "process_kt", "cement_fuel": "fuel_kt"}[subsector]
        rate = [_surveyed("x", f"surveyed_{subsector}", p[column] * 1000, "t CO2"), replace(cement_t, op="/")]
    return Working([] if plant == cement.AMMC else _plant_output(y, plant, p, row), rate)


def _plant_output(y: _Year, plant: str, p: Mapping[str, float], row: Mapping[str, str]) -> list[Step]:
    """Tonnes of cement in a year before the survey."""
    steps = [_surveyed("x", "surveyed_cement", p["cement_kt"] * 1000, "t cement")]
    if plant == cement.HUAXIN:
        steps += [
            y.statistic("x", "national_cement", "cement", "thousand t", "country"),
            y.statistic("/", "national_cement", "cement", "thousand t", "country", year=cement.SURVEY_YEAR),
        ]
    capacity = p["capacity_kt"] * 1000
    if result(steps) > capacity:
        steps.append(_surveyed("min", "capacity", capacity, "t cement"))
    if (share := float(row["share_of_year"])) != 1:
        steps.append(y.constant("x", "share_of_year", share, "share", cement.HISTORY))
    return steps


def _surveyed_power(y: _Year, p: Mapping[str, float]) -> list[Step]:
    """The survey turned electricity into CO2 with one factor. It is taken out again, and the year's own factor goes in."""
    return [
        _surveyed("x", "surveyed_cement_electricity", p["electricity_kt"] * 1000, "t CO2"),
        Step("/", "survey_grid_factor", cement.SURVEY_GRID, "t/MWh", cement.SURVEY_YEAR, source_ref=cement.GRID_SOURCE),
        _surveyed("/", "surveyed_cement", p["cement_kt"] * 1000, "t cement"),
        y.factor("x", "grid_factor", "grid_electricity", "CO2"),
    ]


def _default_rate(y: _Year, subsector: str) -> list[Step]:
    """The survey's default rates, for a plant that sent no data."""
    if subsector == "cement_process":
        return [
            _survey_default("x", "clinker_ratio", cement.CLINKER_RATIO, "t/t"),
            _survey_default("x", "process_per_clinker", cement.PROCESS_T_PER_T, "t/t"),
        ]
    return [
        _survey_default("x", "power_per_cement", cement.KWH_PER_T / 1000, "MWh/t"),
        y.factor("x", "grid_factor", "grid_electricity", "CO2"),
    ]


def _kiln_gas(y: _Year, plant: str, p: Mapping[str, float]) -> list[Step]:
    if plant == cement.AMMC:
        step, clinker_ratio, kcal_per_kg = _survey_default, cement.CLINKER_RATIO, cement.KCAL_PER_KG
    else:
        step, clinker_ratio = _surveyed, p["clinker_ratio"]
        kcal_per_kg = p.get("kcal_per_kg_clinker", cement.KCAL_PER_KG)
    return [
        step("x", "clinker_ratio", clinker_ratio, "t/t"),
        step("x", "heat_per_clinker", kcal_per_kg * 4.184 / 1e6, "TJ/t"),
        y.factor("x", "gas_factor", "natural_gas", "CO2"),
    ]
