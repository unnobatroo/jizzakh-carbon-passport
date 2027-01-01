"""The rows of a run, collected first and written in one batch."""

from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass, field

import psycopg

from etl.calc_engine import allocate
from etl.shares import SHARE, YEARS, Weights


@dataclass
class Rows:
    """Collects observations. `weights` says how each sharing rule splits a regional total."""

    weights: Mapping[str, Weights]
    rows: list[dict] = field(default_factory=list)

    def add(self, **row) -> None:
        self.rows.append(row)

    def shared(
        self,
        rule: str,
        totals: Mapping[int, float],
        range_pct: tuple[float, float],
        *,
        activity: Mapping[int, float],
        unit: str,
        gas: str,
        years: Iterable[int] = YEARS,
        breaks: Collection[int] = (),
        **row,
    ) -> None:
        """One regional total a year, split between districts. The activity behind it is split the same way."""
        allocation_pct, method = SHARE[rule]
        low, high = range_pct
        for year in years:
            weights = self.weights[rule](year)
            activity_here = allocate(activity[year], weights)
            for code, value in allocate(totals[year], weights).items():
                self.add(
                    district=code,
                    year=year,
                    gas=gas,
                    activity_value=activity_here[code],
                    activity_unit=unit,
                    uncertainty_low_pct=low,
                    uncertainty_high_pct=high,
                    allocation_uncertainty_pct=allocation_pct,
                    allocation_method=method,
                    is_series_break=year in breaks,
                    data_tier=1,
                    **{"emissions_tco2e" if gas == "CO2e" else "mass_t": value},
                    **row,
                )

    def write(self, conn: psycopg.Connection, run_id: int) -> None:
        columns = [
            "inventory_run_id",
            "spatial_unit_id",
            "point_source_id",
            "year",
            "gpc_sector",
            "subsector",
            "scope",
            "gas",
            "activity_value",
            "activity_unit",
            "mass_t",
            "emissions_tco2e",
            "co2e_gwp_ar_version",
            "missing_reason",
            "data_tier",
            "series_method",
            "allocation_method",
            "is_series_break",
            "uncertainty_low_pct",
            "uncertainty_high_pct",
            "allocation_uncertainty_pct",
            "output_low_pct",
            "output_high_pct",
            "emission_factor_id",
            "snapshot_id",
            "source_ref",
        ]
        units = dict(conn.execute("SELECT code, id FROM spatial_units WHERE unit_type = 'district'").fetchall())
        plants = dict(conn.execute("SELECT name, id FROM point_sources").fetchall())
        defaults = dict.fromkeys(columns) | {
            "inventory_run_id": run_id,
            "scope": "scope_1",
            "is_series_break": False,
            "series_method": "uncalibrated_proxy",
        }
        records = [
            defaults
            | {k: v for k, v in r.items() if k not in ("district", "plant")}
            | {"spatial_unit_id": units.get(r.get("district")), "point_source_id": plants.get(r.get("plant"))}
            for r in self.rows
        ]
        with conn.cursor() as cur:
            cur.executemany(
                f"INSERT INTO activity_observations ({', '.join(columns)}) "
                f"VALUES ({', '.join(f'%({c})s' for c in columns)})",
                records,
            )
