"""The rows of a run, collected first and written in one batch."""

from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field

import psycopg

from etl.calc_engine import allocate
from etl.shares import SHARE, YEARS


@dataclass
class Rows:
    """Collects observations and writes them in one batch."""

    years: range = YEARS
    rows: list[dict] = field(default_factory=list)

    def add(self, **row) -> None:
        self.rows.append(row)

    def shared(self, totals: Mapping[int, float], weights: Callable[[int], dict[str, float]], share: str,
               low_high: tuple[float, float], *, years: Iterable[int] | None = None, activity: tuple[Mapping[int, float], str], breaks: tuple[int, ...] = (), gas: str,
               **row) -> None:
        """One regional total a year, split between districts. The activity behind it (figures, unit) is split the same way."""
        pct, how = SHARE[share]
        key = "emissions_tco2e" if gas == "CO2e" else "mass_t"
        for year in years or self.years:
            behind = allocate(activity[0][year], weights(year))
            for code, value in allocate(totals[year], weights(year)).items():
                self.add(district=code, year=year, gas=gas, activity_value=behind[code], activity_unit=activity[1], uncertainty_low_pct=low_high[0], uncertainty_high_pct=low_high[1],
                         allocation_uncertainty_pct=pct, allocation_method=how, is_series_break=year in breaks,
                         data_tier=1, **{key: value}, **row)

    def write(self, conn: psycopg.Connection, run_id: int) -> None:
        columns = ["inventory_run_id", "spatial_unit_id", "point_source_id", "year", "gpc_sector", "subsector", "scope", "gas",
                   "activity_value", "activity_unit", "mass_t", "emissions_tco2e", "co2e_gwp_ar_version", "missing_reason",
                   "data_tier", "series_method", "allocation_method", "is_series_break", "uncertainty_low_pct",
                   "uncertainty_high_pct", "allocation_uncertainty_pct", "output_low_pct", "output_high_pct", "emission_factor_id", "snapshot_id", "source_ref"]
        units = dict(conn.execute("SELECT code, id FROM spatial_units WHERE unit_type = 'district'").fetchall())
        plants = dict(conn.execute("SELECT name, id FROM point_sources").fetchall())
        defaults = dict.fromkeys(columns) | {"inventory_run_id": run_id, "scope": "scope_1", "is_series_break": False,
                                             "series_method": "uncalibrated_proxy"}
        records = [defaults | {k: v for k, v in r.items() if k not in ("district", "plant")}
                   | {"spatial_unit_id": units.get(r.get("district")), "point_source_id": plants.get(r.get("plant"))}
                   for r in self.rows]
        with conn.cursor() as cur:
            cur.executemany(f"INSERT INTO activity_observations ({', '.join(columns)}) "
                            f"VALUES ({', '.join(f'%({c})s' for c in columns)})", records)
