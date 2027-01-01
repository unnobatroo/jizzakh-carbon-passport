"""Everything a run reads, in one place: statistics, factors, and the stored file behind each of them."""

from collections.abc import Mapping
from dataclasses import dataclass

import psycopg

from etl import siat
from etl.seed import load_factors
from etl.shares import NATIONAL_FILE, YEARS, Weights, drivers, national, weights_by_rule

GRID = ("grid_electricity", "CO2")


@dataclass(frozen=True)
class Inputs:
    tables: Mapping[str, siat.Table]
    factors: Mapping[tuple[str, str | None], dict]  # the same in every year of the run
    grid: Mapping[int, dict]  # the grid factor, the only one that changes by year
    national: Mapping[str, Mapping[int, float]]
    weights: Mapping[str, Weights]  # by the rules in shares.SHARE
    snapshot_ids: Mapping[str, int]  # by file name

    @classmethod
    def load(cls, conn: psycopg.Connection, snapshot_ids: Mapping[str, int]) -> "Inputs":
        by_year = {year: load_factors(conn, year) for year in YEARS}
        fixed = [{key: f["id"] for key, f in factors.items() if key != GRID} for factors in by_year.values()]
        if any(ids != fixed[-1] for ids in fixed):
            raise ValueError("a factor changes inside the run's years: look factors up by year")
        tables = {name: siat.load(name) for name in siat.TABLES}
        return cls(
            tables=tables,
            factors=by_year[YEARS[-1]],
            grid={year: factors[GRID] for year, factors in by_year.items()},
            national=national(),
            weights=weights_by_rule(drivers(tables)),
            snapshot_ids=snapshot_ids,
        )

    def factor(self, activity: str, gas: str | None = None) -> float:
        return self.factors[activity, gas]["value"]

    def factor_range(self, activity: str, gas: str | None = None) -> tuple[float, float]:
        row = self.factors[activity, gas]
        return row["uncertainty_low_pct"], row["uncertainty_high_pct"]

    def factor_id(self, activity: str, gas: str | None = None) -> int:
        return self.factors[activity, gas]["id"]

    def region(self, table: str, scale: float = 1) -> dict[int, float]:
        """A regional series for every year of the run. `scale` turns thousands into units."""
        series = self.tables[table].region
        return {year: series[year] * scale for year in YEARS}

    def table_id(self, table: str) -> int:
        return self.snapshot_ids[siat.file_name(table)]

    @property
    def national_id(self) -> int:
        return self.snapshot_ids[NATIONAL_FILE]
