"""Cement plants as point sources: a 2025 plant survey, carried back with satellite evidence of when each kiln ran.

Four plants are in the survey. Two have a known position and are booked. The other two are listed as not included.
"""

import csv
import io
from dataclasses import dataclass

from etl import siat, snapshots
from etl.calc_engine import combine_pct

SURVEY = "cement_survey_2025.csv"
HISTORY = "cement_kiln_history.csv"  # per year: share of the year run, fuel, output where there is a figure, and the evidence
SOURCE = "CERR/UNDP cement baseline 2026, Table 4.2"
HUAXIN, AMMC = "Huaxin Cement Jizzakh", "Jizzakh Cement Plant (AMMC-built)"
SURVEY_YEAR = 2025
# The survey's own defaults for a plant that sent no data, used for the AMMC kiln.
CLINKER_RATIO, KCAL_PER_KG, PROCESS_T_PER_T, KWH_PER_T = 0.82, 961, 0.5273, 80
# Ranges in percent, by judgement. Huaxin: first-stage capacity (1.2 to 1.5 Mt a year) is up to 56% above the 2021 estimate.
# AMMC: Climate TRACE puts Huaxin's 2025 output at a third of the surveyed figure, so its plant estimates are weak.
OUTPUT_RANGE = {HUAXIN: (40, 60), AMMC: (60, 40)}
IF_OTHER_FUEL = {"gas": (5, 85), "coal": (46, 5)}  # the same heat from the other fuel

# subsector, reason, codes of the districts concerned (None: all, because the plant could be in any of them)
NOT_INCLUDED = [
    ("cement_jizzakh_cement_mcj", ("the plant survey lists 'Jizzakh Cement MCJ' with 496.9 kt CO2 in 2025, worked out from default values. No "
     "directory gives it an address and satellite heat shows no second large kiln in the region, so it may be a duplicate entry"), None),
    ("cement_dal_teknik_zomin", "the plant survey reports 6.5 kt process and 5.3 kt fuel CO2 in 2025; no coordinates yet", ("1708218",)),
]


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


def survey() -> dict[str, dict[str, float]]:
    rows = csv.DictReader(io.StringIO(snapshots.read(SURVEY).decode()))
    return {r["plant"]: {k: float(v) for k, v in r.items() if k not in ("plant", "name_in_report") and v} for r in rows}


def load(years: range, gas_tj_per_mcm: float, gas_t_per_tj: float, grid_t_per_mwh: float) -> list[Source]:
    """Huaxin before 2025 follows national cement output, held below its capacity. AMMC's output comes from the history file."""
    plants, national = survey(), siat.load("cement").country
    history = {(r["plant"], int(r["year"])): r for r in csv.DictReader(io.StringIO(snapshots.read(HISTORY).decode()))}
    out = []

    def book(plant, year, cement_kt, process, fuel, power, ranges, method, note, gas_tj=0.0, is_break=False):
        for scope, sector, subsector, tonnes, pct in (
            ("scope_1", "ippu", "cement_process", process, ranges[0]),
            ("scope_1", "stationary_energy", "cement_fuel", fuel, ranges[1]),
            ("scope_2", "stationary_energy", "cement_electricity", power, ranges[2]),
        ):
            out.append(Source(plant, year, scope, sector, subsector, tonnes, pct if tonnes else (0, 0), cement_kt * 1000, method,
                              gas_tj / gas_tj_per_mcm if subsector == "cement_fuel" else 0, is_break and subsector == "cement_fuel", note))

    for plant in (HUAXIN, AMMC):
        p = plants[plant]
        for y in years:
            row = history.get((plant, y))
            if y == SURVEY_YEAR:
                book(plant, y, p["cement_kt"], p["process_kt"] * 1000, p["fuel_kt"] * 1000, p["electricity_kt"] * 1000,
                     ((7, 7), (10, 10), (15, 15)), "measured", SOURCE)
                continue
            if row is None:  # before it opened; the database refuses anything but zero then
                book(plant, y, 0, 0, 0, 0, ((0, 0),) * 3, "spliced_surrogate", "not yet built")
                continue
            if plant == HUAXIN:
                output = min(p["capacity_kt"], p["cement_kt"] * national[y] / national[SURVEY_YEAR]) * float(row["share_of_year"])
                level = output / p["cement_kt"]
                process, power, solid = (p[k] * 1000 * level for k in ("process_kt", "electricity_kt", "fuel_kt"))
                clinker, kcal = output * p["clinker_ratio"], p["kcal_per_kg_clinker"]
                method, base = "spliced_surrogate", f"{SOURCE}, carried back by national cement output (SIAT 3902)"
            else:
                output = float(row["cement_kt"])
                clinker, kcal = output * CLINKER_RATIO, KCAL_PER_KG
                process, power, solid = clinker * PROCESS_T_PER_T * 1000, output * KWH_PER_T * grid_t_per_mwh, None
                method, base = "uncalibrated_proxy", "Output estimate x the survey's default rates"
            # kt clinker x kcal per kg = 1e9 kcal; x 4.184 / 1000 = TJ
            heat = clinker * kcal * 4.184 / 1000
            on_gas = row["fuel"] == "gas"
            spread = OUTPUT_RANGE[plant]
            previous = history.get((plant, y - 1))
            book(plant, y, output, process, heat * gas_t_per_tj if on_gas else solid, power,
                 (combine_pct((7, 7), spread), combine_pct((10, 10), spread, IF_OTHER_FUEL[row["fuel"]]), combine_pct((15, 15), spread)),
                 method, f"{base}. Kiln on {row['fuel']}. {row['evidence']}", heat if on_gas else 0.0,
                 previous is not None and previous["fuel"] != row["fuel"])
    return out
