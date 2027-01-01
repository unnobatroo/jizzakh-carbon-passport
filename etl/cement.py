"""Cement plants as point sources: a 2025 plant survey, carried back with satellite evidence of when each kiln ran.

All four plants of the survey are booked. "Jizzakh Cement MCJ" in the survey is "Jizzax sement" in Forish: Jalol confirmed the
company on 26 December 2026 from regional government news, and Sentinel-2 shows the plant. See docs/05, section 2.2.
"""

import csv
import io
from collections.abc import Iterable, Mapping
from dataclasses import dataclass

from etl import siat, snapshots
from etl.calc_engine import combine_pct

SURVEY = "cement_survey_2025.csv"
HISTORY = "cement_kiln_history.csv"  # per year: share of the year run, fuel, output where there is a figure, and the evidence
SOURCE = "CERR/UNDP cement baseline 2026, Table 4.2"
DEFAULT_SOURCE = SOURCE + ", default for a plant that sent no data"
GRID_SOURCE = "CERR for UNDP, cement baseline (2026), credited there to the IEA's 2024 edition"
HUAXIN, AMMC, JIZZAX, DAL = "Huaxin Cement Jizzakh", "Jizzakh Cement Plant (AMMC-built)", "Jizzax sement", "Dal Teknik Zomin"
SURVEY_YEAR = 2025
# The survey's own defaults for a plant that sent no data, used for the AMMC kiln.
CLINKER_RATIO, KCAL_PER_KG, PROCESS_T_PER_T, KWH_PER_T = 0.82, 961, 0.5273, 80
SURVEY_GRID = 0.569  # t CO2 per MWh the survey used for every plant; taken out again so that each year gets its own factor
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


def survey() -> dict[str, dict[str, float]]:
    rows = csv.DictReader(io.StringIO(snapshots.read(SURVEY).decode()))
    return {r["plant"]: {k: float(v) for k, v in r.items() if k not in ("plant", "name_in_report") and v} for r in rows}


def load(years: Iterable[int], gas_tj_per_mcm: float, gas_t_per_tj: float, grid_t_per_mwh: Mapping[int, float]) -> list[Source]:
    """Before 2025, Huaxin follows national cement output, held below its capacity, and Jizzax sement its hot nights. AMMC's output
    comes from the history file. Dal Teknik has 2025 only."""
    plants, national = survey(), siat.load("cement").country
    history = {(r["plant"], int(r["year"])): r for r in csv.DictReader(io.StringIO(snapshots.read(HISTORY).decode()))}
    out = []

    def book(plant, year, cement_kt, process, fuel, power, ranges, method, note, gas_tj=0.0, is_break=False, spread=(0, 0)):
        for scope, sector, subsector, tonnes, pct in (
            ("scope_1", "ippu", "cement_process", process, ranges[0]),
            ("scope_1", "stationary_energy", "cement_fuel", fuel, ranges[1]),
            ("scope_2", "stationary_energy", "cement_electricity", power, ranges[2]),
        ):
            out.append(Source(plant, year, scope, sector, subsector, tonnes, pct if tonnes else (0, 0), cement_kt * 1000, method,
                              gas_tj / gas_tj_per_mcm if subsector == "cement_fuel" else 0, is_break and subsector == "cement_fuel", note, spread if tonnes else (0, 0)))

    for plant in (HUAXIN, AMMC, JIZZAX, DAL):
        p = plants[plant]
        survey_mwh = p["electricity_kt"] * 1000 / SURVEY_GRID
        for y in years:
            row = history.get((plant, y))
            default = DEFAULTS_RANGE if plant in DEFAULTED or (plant == AMMC and y != SURVEY_YEAR) else (0, 0)
            if y == SURVEY_YEAR:
                book(plant, y, p["cement_kt"], p["process_kt"] * 1000, p["fuel_kt"] * 1000, survey_mwh * grid_t_per_mwh[y],
                     [combine_pct(r, default) for r in ((7, 7), (10, 10), (15, 15))],
                     "uncalibrated_proxy" if plant in DEFAULTED else "measured", SOURCE + (", with its default rates" if plant in DEFAULTED else ""))
                continue
            if plant == DAL:
                continue
            if row is None:  # before it opened; the database refuses anything but zero then
                book(plant, y, 0, 0, 0, 0, ((0, 0),) * 3, "spliced_surrogate", "not yet built")
                continue
            if plant != AMMC:
                full_year = min(p["capacity_kt"], p["cement_kt"] * national[y] / national[SURVEY_YEAR]) if plant == HUAXIN else p["cement_kt"]
                output = full_year * float(row["share_of_year"])
                level = output / p["cement_kt"]
                process, solid, power = p["process_kt"] * 1000 * level, p["fuel_kt"] * 1000 * level, survey_mwh * level * grid_t_per_mwh[y]
                clinker, kcal = output * p["clinker_ratio"], p.get("kcal_per_kg_clinker", KCAL_PER_KG)
                how = "national cement output (SIAT 3902)" if plant == HUAXIN else "nights with satellite-detected heat"
                method, base = "spliced_surrogate", f"{SOURCE}, carried back by {how}"
            else:
                output = float(row["cement_kt"])
                clinker, kcal = output * CLINKER_RATIO, KCAL_PER_KG
                process, power, solid = clinker * PROCESS_T_PER_T * 1000, output * KWH_PER_T * grid_t_per_mwh[y], None
                method, base = "uncalibrated_proxy", "Output estimate x the survey's default rates"
            # kt clinker x kcal per kg = 1e9 kcal; x 4.184 / 1000 = TJ
            heat = clinker * kcal * 4.184 / 1000
            on_gas = row["fuel"] == "gas"
            spread = OUTPUT_RANGE[plant]
            previous = history.get((plant, y - 1))
            book(plant, y, output, process, heat * gas_t_per_tj if on_gas else solid, power,
                 (combine_pct((7, 7), spread, default), combine_pct((10, 10), spread, default, IF_OTHER_FUEL[row["fuel"]]),
                  combine_pct((15, 15), spread, default)),
                 method, f"{base}. Kiln on {row['fuel']}. {row['evidence']}", heat if on_gas else 0.0,
                 previous is not None and previous["fuel"] != row["fuel"], spread)
    return out
