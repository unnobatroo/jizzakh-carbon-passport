"""Uzbekistan statistics (SIAT). Only the CSV exports carry districts; the JSON tables stop at the region."""

import csv
import io
import re
from collections.abc import Callable
from dataclasses import dataclass

from etl import snapshots

URL = "https://api.siat.stat.uz/media/uploads/sdmx/sdmx_data_{}.csv"
LICENCE = "SIAT, National Statistics Committee of Uzbekistan, open statistics"
COUNTRY, REGION = "1700", "1708"
ZOMIN, ZARBDOR = "1708218", "1708220"
BOUNDARY_CHANGE = 2018  # part of Zomin moved to Zarbdor; figures for 2018 and later are on today's boundaries

TABLES = {  # name: (table id, unit as SIAT states it)
    "population": (246, "thousand people"),
    "area": (2834, "thousand km2"),
    "gas": (3728, "million m3"),
    "gas_access": (1243, "% of dwellings"),
    "lpg": (3729, "tonnes"),
    "electricity": (2684, "GWh"),
    "cars": (3549, "private cars"),
    "cattle": (2033, "thousand head, cows included"),
    "cows": (2034, "thousand head"),
    "sheep_goats": (2035, "thousand head"),
    "horses": (2036, "head"),
    "milk_2026": (4781, "thousand tonnes"),
    "meat_2026": (4783, "thousand tonnes live weight"),
    "irrigated_sown": (2760, "ha"),
    "grain": (2038, "ha"),
    "cotton": (2039, "ha"),
    "vegetables": (2041, "ha"),
    "fodder": (351, "ha"),
    "orchards": (2043, "ha"),
    "cement": (3902, "thousand tonnes"),
}

Series = dict[int, float]


@dataclass(frozen=True)
class Table:
    country: Series
    region: Series
    districts: dict[str, Series]  # only years that are really published


def file_name(name: str) -> str:
    return f"siat_{TABLES[name][0]}.csv"


def refresh() -> None:
    for number, _ in TABLES.values():
        snapshots.download(f"siat_{number}.csv", URL.format(number), LICENCE)


def parse(data: bytes, is_share: bool = False) -> Table:
    """Columns are found by header, because some tables list years out of order.

    SIAT writes 0 for "not published". A year's district zeros are real only if the districts add up to the region.
    Quarters count from January, so the latest published quarter of a year stands for it, until the full year appears.
    The period is chosen once for all rows: a district's real zero must not be filled from an earlier quarter.
    For percentages, which do not add up, a year counts as published when any district is above zero.
    """
    raw = {row["Code"]: row for row in csv.DictReader(io.StringIO(data.decode("utf-8-sig")))}
    headers = sorted(
        (k for k in next(iter(raw.values())) if re.match(r"(19|20)\d\d($|-)", k)), key=lambda k: (k[:4], len(k) == 4, k)
    )
    period = {}
    for code in (COUNTRY, REGION):  # the region's own latest period wins over the country's
        period |= {int(k[:4]): k for k in headers if float(raw.get(code, {}).get(k) or 0)}
    rows = {code: {y: float(row[k]) for y, k in period.items() if row[k]} for code, row in raw.items()}
    region = rows.get(REGION, {})
    districts = {code: years for code, years in rows.items() if len(code) == 7 and code.startswith(REGION)}
    totals = {y: sum(d.get(y, 0) for d in districts.values()) for y in region}
    published = {y for y, total in totals.items() if total > 0 and (is_share or abs(total / region[y] - 1) < 0.02)}
    return Table(
        country={y: v for y, v in rows.get(COUNTRY, {}).items() if v > 0},
        region={y: v for y, v in region.items() if v > 0},
        districts={code: {y: v for y, v in years.items() if y in published} for code, years in districts.items()},
    )


def load(name: str) -> Table:
    return parse(snapshots.read(file_name(name)), is_share=TABLES[name][1].startswith("%"))


def on_current_boundaries(districts: dict[str, Series]) -> dict[str, Series]:
    """Rebuild Zomin and Zarbdor before 2018 as one unit, split by their 2018 shares. For amounts, not percentages."""
    a, b = districts[ZOMIN], districts[ZARBDOR]
    share = a[BOUNDARY_CHANGE] / (a[BOUNDARY_CHANGE] + b[BOUNDARY_CHANGE])

    def rebuilt(series: Series, part: float) -> Series:
        return {y: v if y >= BOUNDARY_CHANGE else part * (a[y] + b[y]) for y, v in series.items()}

    return districts | {ZOMIN: rebuilt(a, share), ZARBDOR: rebuilt(b, 1 - share)}


def held(series: Series) -> Callable[[int], float]:
    """The value for a year, or the nearest published year when that one is missing."""
    return lambda year: series[min(series, key=lambda y: (abs(y - year), y))]
