"""How a figure for the country or the region is brought down to a smaller area."""

from collections.abc import Callable, Mapping

from etl import siat, snapshots

YEARS = range(2015, 2026)
NATIONAL_FILE = "national_inventory.csv"

Weights = Callable[[int], dict[str, float]]  # a figure for every district, in a year

# Error from sharing a regional total between districts, in percent. No source states these: they are judgement.
SHARE = {
    "gas": (30, "population x share of dwellings with gas"),
    "lpg": (40, "population x share of dwellings without gas"),
    "population": (40, "population"),
    "cows": (30, "milk output by district, January-September 2026"),
    "herd": (40, "livestock slaughtered by district, January-September 2026"),
    "crops": (40, "sown area by district; 2021 shares held from 2022"),
    "orchards": (40, "fruit area by district; 2021 shares held from 2022"),
}


def national() -> dict[str, dict[int, float]]:
    rows = snapshots.rows(NATIONAL_FILE)
    return {k: {int(r["year"]): float(r[k]) for r in rows} for k in rows[0] if k != "year"}


def scaled(series: Mapping[int, float], country: Mapping[int, float], region: Mapping[int, float]) -> dict[int, float]:
    """National figure x Jizzakh's share of a driver. After the last national year its rate per unit of driver is held."""
    rate = siat.held({y: series[y] / country[y] for y in series})
    return {y: rate(y) * region[y] for y in YEARS}


def times(series: Mapping[int, float], factor: float) -> dict[int, float]:
    return {y: v * factor for y, v in series.items()}


def drivers(t: Mapping[str, siat.Table]) -> dict[str, Weights]:
    """What regional totals are shared by: a figure for every district, by year."""
    people = siat.on_current_boundaries(t["population"].districts)
    codes = sorted(people)
    crop_tables = [siat.on_current_boundaries(t[n].districts) for n in ("cotton", "grain", "vegetables", "fodder")]
    series = {
        "people": {c: people[c].__getitem__ for c in codes},
        "gas_access": {c: siat.held(t["gas_access"].districts[c]) for c in codes},
        "crops": {
            c: siat.held({y: sum(table[c][y] for table in crop_tables) for y in crop_tables[0][c]}) for c in codes
        },
        "fruit": {c: siat.held(s) for c, s in siat.on_current_boundaries(t["orchards"].districts).items()},
        "milk": {c: siat.held(t["milk_2026"].districts[c]) for c in codes},
        "meat": {c: siat.held(t["meat_2026"].districts[c]) for c in codes},
    }
    return {name: lambda year, of=of: {c: of[c](year) for c in codes} for name, of in series.items()}


def weights_by_rule(by: Mapping[str, Weights]) -> dict[str, Weights]:
    """The weights behind each rule of SHARE, from the figures of `drivers`."""

    def people_with_gas(year: int) -> dict[str, float]:
        access = by["gas_access"](year)
        return {code: people * access[code] for code, people in by["people"](year).items()}

    def people_without_gas(year: int) -> dict[str, float]:
        access = by["gas_access"](year)
        return {code: people * (100 - access[code]) for code, people in by["people"](year).items()}

    return {
        "gas": people_with_gas,
        "lpg": people_without_gas,
        "population": by["people"],
        "cows": by["milk"],
        "herd": by["meat"],
        "crops": by["crops"],
        "orchards": by["fruit"],
    }
