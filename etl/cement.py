"""Cement plants as point sources: a 2025 plant survey, carried back only where the evidence allows it.

Four plants are in the survey. Two have a known position and are booked. The other two are listed as not included.
"""

import csv
import io
from dataclasses import dataclass

from etl import siat, snapshots
from etl.calc_engine import combine_pct

SURVEY = "cement_survey_2025.csv"
SOURCE = "CERR/UNDP cement baseline 2026, Table 4.2"
HUAXIN, AMMC = "Huaxin Cement Jizzakh", "Jizzakh Cement Plant (AMMC-built)"
HUAXIN_START, SURVEY_YEAR = 2020, 2025
OUTPUT_RANGE = (40, 75)  # judgement: a kiln running at its first-stage 1.5 Mt a year would be 77% above the 2020 estimate
IF_COAL = (5, 85)  # the same heat from the solid fuel seen in 2025 gives 84% more CO2 than gas

# subsector, reason, codes of the districts concerned (None: all, because the plant could be in any of them)
NOT_INCLUDED = [
    ("cement_jizzakh_cement_mcj", ("the plant survey reports 280.2 kt process and 216.7 kt fuel CO2 in 2025 for a company it calls "
     "'Jizzakh Cement MCJ', but gives no district; add 496.9 kt to the region once its site is known"), None),
    ("cement_dal_teknik_zomin", "the plant survey reports 6.5 kt process and 5.3 kt fuel CO2 in 2025; no coordinates yet", ("1708218",)),
]
AMMC_KILN_UNKNOWN = "ran a kiln from 2014 and only ground bought clinker in 2025; output and the year the kiln stopped are not published"


@dataclass(frozen=True)
class Source:
    plant: str
    year: int
    scope: str
    sector: str
    subsector: str
    co2_t: float | None
    range_pct: tuple[float, float] | None = None
    method: str = "measured"
    gas_mcm: float = 0  # kiln gas, to be taken out of the regional gas that is shared between homes
    is_break: bool = False
    note: str = SOURCE


def survey() -> dict[str, dict[str, float]]:
    rows = csv.DictReader(io.StringIO(snapshots.read(SURVEY).decode()))
    return {r["plant"]: {k: float(v) for k, v in r.items() if k not in ("plant", "name_in_report") and v} for r in rows}


def load(years: range, gas_tj_per_mcm: float, gas_t_per_tj: float) -> list[Source]:
    """Huaxin before 2025 follows national cement output, capped at its capacity.

    Its impact assessment names natural gas as the only first-stage fuel, while the 2025 survey figures only fit solid fuel.
    The year of the change is unknown, so gas is assumed until 2024 with a range that reaches coal.
    """
    plants, national = survey(), siat.load("cement").country
    h = plants[HUAXIN]
    out = []
    for y in years:
        output = min(h["capacity_kt"], h["cement_kt"] * national[y] / national[SURVEY_YEAR]) if y >= HUAXIN_START else 0
        level = output / h["cement_kt"]
        surveyed = y == SURVEY_YEAR
        # kt cement x clinker share x kcal per kg clinker = 1e9 kcal; x 4.184 = TJ
        heat = 0 if surveyed else output * h["clinker_ratio"] * h["kcal_per_kg_clinker"] * 4.184 / 1000
        fuel = h["fuel_kt"] * 1000 if surveyed else heat * gas_t_per_tj
        method = "measured" if surveyed else "spliced_surrogate"
        note = SOURCE if surveyed else f"{SOURCE}, carried back by national cement output (SIAT 3902)"

        def rng(own: float, *extra, before=output == 0, surveyed=surveyed) -> tuple[float, float]:
            if before:
                return 0, 0
            return (own, own) if surveyed else combine_pct((own, own), OUTPUT_RANGE, *extra)

        out += [
            Source(HUAXIN, y, "scope_1", "ippu", "cement_process", h["process_kt"] * 1000 * level, rng(7), method, note=note),
            Source(HUAXIN, y, "scope_1", "stationary_energy", "cement_fuel", fuel, rng(10, IF_COAL), method, heat / gas_tj_per_mcm,
                   surveyed, note if surveyed else f"{note}; gas assumed, from the impact assessment"),
            Source(HUAXIN, y, "scope_2", "stationary_energy", "cement_electricity", h["electricity_kt"] * 1000 * level, rng(15), method, note=note),
        ]
        a = plants[AMMC]
        for scope, sector, subsector, key, own in (("scope_1", "ippu", "cement_process", "process_kt", 0),
                                                   ("scope_1", "stationary_energy", "cement_fuel", "fuel_kt", 0),
                                                   ("scope_2", "stationary_energy", "cement_electricity", "electricity_kt", 15)):
            if surveyed:
                out.append(Source(AMMC, y, scope, sector, subsector, a[key] * 1000, (own, own)))
            elif scope == "scope_1":
                out.append(Source(AMMC, y, scope, sector, subsector, None, note=AMMC_KILN_UNKNOWN))
    return out
