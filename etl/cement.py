"""Cement plants as point sources: a 2025 plant survey, carried back with satellite evidence of when each kiln ran.

All four plants of the survey are booked. "Jizzakh Cement MCJ" in the survey is "Jizzax sement" in Forish: Jalol confirmed the
company on 26 December 2026 from regional government news, and Sentinel-2 shows the plant. See docs/05, section 2.2.
"""

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from itertools import product

from etl import siat, snapshots
from etl.calc_engine import combine_pct

SURVEY = "cement_survey_2025.csv"
HISTORY = (
    "cement_kiln_history.csv"  # per year: share of the year run, fuel, output where there is a figure, and the evidence
)
SOURCE = "CERR/UNDP cement baseline 2026, Table 4.2"
DEFAULT_SOURCE = SOURCE + ", default for a plant that sent no data"
GRID_SOURCE = "CERR for UNDP, cement baseline (2026), credited there to the IEA's 2024 edition"
HUAXIN, AMMC, JIZZAX, DAL = (
    "Huaxin Cement Jizzakh",
    "Jizzakh Cement Plant (AMMC-built)",
    "Jizzax sement",
    "Dal Teknik Zomin",
)
SURVEY_YEAR = 2025
# The survey's own defaults for a plant that sent no data, used for the AMMC kiln.
CLINKER_RATIO, KCAL_PER_KG, PROCESS_T_PER_T, KWH_PER_T = 0.82, 961, 0.5273, 80
SURVEY_GRID = (
    0.569  # t CO2 per MWh the survey used for every plant; taken out again so that each year gets its own factor
)
# Ranges in percent, by judgement. Huaxin: first-stage capacity (1.2 to 1.5 Mt a year) is up to 56% above the 2021 estimate.
# AMMC: Climate TRACE puts Huaxin's 2025 output at a third of the surveyed figure, so its plant estimates are weak.
# Jizzax sement in 2024: 12 of 2025's 49 hot nights give 122 kt, five of twelve months give 207 kt, so the range reaches up to both.
OUTPUT_RANGE = {HUAXIN: (40, 60), AMMC: (60, 40), JIZZAX: (40, 70)}
DEFAULTED = (JIZZAX, DAL)  # the survey filled in its default clinker ratio, heat and power for them
DEFAULTS_RANGE = (30, 30)  # judgement, on top of the survey's own ranges
IF_OTHER_FUEL = {"gas": (5, 85), "coal": (46, 5)}  # the same heat from the other fuel
DAL_BEFORE_SURVEY = "the plant survey covers 2025 only; when the kiln started and what it made before are unknown"


@dataclass(frozen=True)
class Source:
    plant: str
    year: int
    scope: str
    sector: str
    subsector: str
    co2_t: float
    range_pct: tuple[float, float]
    cement_t: float  # output behind the emissions; the grinding plant makes cement without kiln CO2
    method: str = "measured"
    gas_mcm: float = 0  # kiln gas, to be taken out of the regional gas that is shared between homes
    is_break: bool = False
    note: str = SOURCE
    output_pct: tuple[float, float] = (0, 0)  # the part of range_pct that all rows of the plant and year share


@dataclass(frozen=True)
class _PlantYear:
    """One plant in one year, before it is split into its three rows."""

    plant: str
    year: int
    cement_kt: float
    process_t: float
    fuel_t: float
    electricity_t: float
    method: str
    note: str
    extra_ranges: tuple[tuple[float, float], ...] = ()  # on top of the survey's own range of each row
    fuel_ranges: tuple[tuple[float, float], ...] = ()  # the same, for fuel only
    output_pct: tuple[float, float] = (0, 0)
    gas_mcm: float = 0
    switched_fuel: bool = False

    def rows(self) -> list[Source]:
        found = []
        for scope, sector, subsector, tonnes, own_range, more in (
            ("scope_1", "ippu", "cement_process", self.process_t, (7, 7), ()),
            ("scope_1", "stationary_energy", "cement_fuel", self.fuel_t, (10, 10), self.fuel_ranges),
            ("scope_2", "stationary_energy", "cement_electricity", self.electricity_t, (15, 15), ()),
        ):
            is_fuel = subsector == "cement_fuel"
            found.append(
                Source(
                    plant=self.plant,
                    year=self.year,
                    scope=scope,
                    sector=sector,
                    subsector=subsector,
                    co2_t=tonnes,
                    range_pct=combine_pct(own_range, *self.extra_ranges, *more) if tonnes else (0, 0),
                    cement_t=self.cement_kt * 1000,
                    method=self.method,
                    gas_mcm=self.gas_mcm if is_fuel else 0,
                    is_break=self.switched_fuel and is_fuel,
                    note=self.note,
                    output_pct=self.output_pct if tonnes else (0, 0),
                )
            )
        return found


def survey() -> dict[str, dict[str, float]]:
    return {
        row["plant"]: {k: float(v) for k, v in row.items() if k not in ("plant", "name_in_report") and v}
        for row in snapshots.rows(SURVEY)
    }


def history() -> dict[tuple[str, int], dict[str, str]]:
    return {(row["plant"], int(row["year"])): row for row in snapshots.rows(HISTORY)}


def load(
    years: Iterable[int], gas_tj_per_mcm: float, gas_t_per_tj: float, grid_t_per_mwh: Mapping[int, float]
) -> list[Source]:
    """Before 2025, Huaxin follows national cement output, held below its capacity, and Jizzax sement its hot nights. AMMC's
    output comes from the history file. Dal Teknik has 2025 only."""
    plants, past = survey(), history()
    found: list[Source] = []
    for plant, year in product((HUAXIN, AMMC, JIZZAX, DAL), years):
        row = past.get((plant, year))
        if year == SURVEY_YEAR:
            found += _surveyed(plant, plants[plant], grid_t_per_mwh[year]).rows()
        elif plant == DAL:
            continue
        elif row is None:  # before it opened; the database refuses anything but zero then
            found += _PlantYear(plant, year, 0, 0, 0, 0, "spliced_surrogate", "not yet built").rows()
        else:
            switched_fuel = (plant, year - 1) in past and past[plant, year - 1]["fuel"] != row["fuel"]
            found += _earlier(
                plant, year, plants[plant], row, switched_fuel, gas_tj_per_mcm, gas_t_per_tj, grid_t_per_mwh[year]
            ).rows()
    return found


def _survey_mwh(p: Mapping[str, float]) -> float:
    return p["electricity_kt"] * 1000 / SURVEY_GRID


def _surveyed(plant: str, p: Mapping[str, float], grid_t_per_mwh: float) -> _PlantYear:
    is_default = plant in DEFAULTED
    return _PlantYear(
        plant=plant,
        year=SURVEY_YEAR,
        cement_kt=p["cement_kt"],
        process_t=p["process_kt"] * 1000,
        fuel_t=p["fuel_kt"] * 1000,
        electricity_t=_survey_mwh(p) * grid_t_per_mwh,
        method="uncalibrated_proxy" if is_default else "measured",
        note=SOURCE + (", with its default rates" if is_default else ""),
        extra_ranges=(DEFAULTS_RANGE,) if is_default else (),
    )


def _earlier(
    plant: str,
    year: int,
    p: Mapping[str, float],
    row: Mapping[str, str],
    switched_fuel: bool,
    gas_tj_per_mcm: float,
    gas_t_per_tj: float,
    grid_t_per_mwh: float,
) -> _PlantYear:
    """A year before the survey, from its row in the history file."""
    if plant == AMMC:
        cement_kt = float(row["cement_kt"])
        clinker_kt, kcal_per_kg = cement_kt * CLINKER_RATIO, KCAL_PER_KG
        process_t = clinker_kt * PROCESS_T_PER_T * 1000
        fuel_t = None  # its kiln only ever burned gas
        electricity_t = cement_kt * KWH_PER_T * grid_t_per_mwh
        method, base = "uncalibrated_proxy", "Output estimate x the survey's default rates"
    else:
        full_year, how = p["cement_kt"], "nights with satellite-detected heat"
        if plant == HUAXIN:
            national = siat.load("cement").country
            full_year = min(p["capacity_kt"], p["cement_kt"] * national[year] / national[SURVEY_YEAR])
            how = "national cement output (SIAT 3902)"
        cement_kt = full_year * float(row["share_of_year"])
        level = cement_kt / p["cement_kt"]
        clinker_kt, kcal_per_kg = cement_kt * p["clinker_ratio"], p.get("kcal_per_kg_clinker", KCAL_PER_KG)
        process_t = p["process_kt"] * 1000 * level
        fuel_t = p["fuel_kt"] * 1000 * level
        electricity_t = _survey_mwh(p) * level * grid_t_per_mwh
        method, base = "spliced_surrogate", f"{SOURCE}, carried back by {how}"
    gas_tj = 0.0
    if row["fuel"] == "gas":
        gas_tj = clinker_kt * kcal_per_kg * 4.184 / 1000  # kt clinker x kcal per kg = 1e9 kcal; x 4.184 / 1000 = TJ
        fuel_t = gas_tj * gas_t_per_tj
    return _PlantYear(
        plant=plant,
        year=year,
        cement_kt=cement_kt,
        process_t=process_t,
        fuel_t=fuel_t,
        electricity_t=electricity_t,
        method=method,
        note=f"{base}. Kiln on {row['fuel']}. {row['evidence']}",
        extra_ranges=(OUTPUT_RANGE[plant], DEFAULTS_RANGE if plant in (AMMC, JIZZAX) else (0, 0)),
        fuel_ranges=(IF_OTHER_FUEL[row["fuel"]],),
        output_pct=OUTPUT_RANGE[plant],
        gas_mcm=gas_tj / gas_tj_per_mcm,
        switched_fuel=switched_fuel,
    )
