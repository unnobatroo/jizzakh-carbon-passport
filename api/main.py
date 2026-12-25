"""Read-only passport API: `uvicorn api.main:app`. Interactive docs at /docs."""

import os
from collections.abc import Iterator
from datetime import datetime
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path, Query
from psycopg.rows import dict_row
from pydantic import BaseModel

from etl.seed import DEFAULT_DATABASE_URL

app = FastAPI(title="Jizzakh carbon passport", version="0.1.0")


class Figure(BaseModel):
    value: float | None
    low: float | None
    high: float | None


class Run(BaseModel):
    version_tag: str
    created_at: datetime
    gwp_ar_version: Literal["AR5", "AR6"]
    is_published: bool
    methodology_notes: str


class Unit(BaseModel):
    code: str
    unit_type: str
    name_en: str
    name_uz: str | None
    name_ru: str | None


class Figures(BaseModel):
    """Four separate figures, tonnes CO2e. Scope 2 is never part of the net balance."""
    year: int
    gross_scope1_tco2e: Figure
    gross_scope2_tco2e: Figure
    lulucf_net_flux_tco2e: Figure
    net_territorial_tco2e: Figure
    removals_share_of_gross_pct: float | None
    tco2e_per_capita: float | None
    tco2e_per_km2: float | None
    vegetation_cover_pct: float | None
    biomass_stock_tc: float | None
    tier_breakdown_pct: dict[Literal["1", "2", "3"], float]


class Component(BaseModel):
    scope: str
    gpc_sector: str
    subsector: str
    tco2e: float
    data_tier: int
    series_methods: list[str]
    is_series_break: bool
    sources: list[str]


class Exclusion(BaseModel):
    districts: list[str]
    reason: str
    scope: str | None = None
    sector: str | None = None
    subsector: str | None = None
    gas: str | None = None


class Passport(Figures):
    unit: Unit
    run: Run
    components: list[Component]
    exclusions: list[Exclusion]


class TimeSeries(BaseModel):
    unit: Unit
    run: Run
    years: list[Figures]


def connection() -> Iterator[psycopg.Connection]:
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL), row_factory=dict_row) as conn:
        conn.read_only = True
        yield conn


Conn = Annotated[psycopg.Connection, Depends(connection)]
Code = Annotated[str, Path(description="SOATO code: 1708 for the region, seven digits for a district")]
RunTag = Annotated[str, Query(description="A run's version tag, or 'latest'. Check is_published in the answer.")]


def _figures(row: dict) -> dict:
    def figure(name: str, low: str, high: str) -> Figure:
        return Figure(value=row[name], low=row[low], high=row[high])

    return row | {
        "gross_scope1_tco2e": figure("gross_scope1_tco2e", "scope1_low_tco2e", "scope1_high_tco2e"),
        "gross_scope2_tco2e": figure("gross_scope2_tco2e", "scope2_low_tco2e", "scope2_high_tco2e"),
        "lulucf_net_flux_tco2e": figure("lulucf_net_flux_tco2e", "lulucf_low_tco2e", "lulucf_high_tco2e"),
        "net_territorial_tco2e": figure("net_territorial_tco2e", "uncertainty_low_tco2e", "uncertainty_high_tco2e"),
        "tier_breakdown_pct": row["tier_breakdown_json"],
    }


def _load(conn: psycopg.Connection, code: str, tag: str, year: int | None = None) -> tuple[dict, dict, list[dict]]:
    unit = conn.execute("SELECT * FROM spatial_units WHERE code = %s", [code]).fetchone()
    if not unit:
        raise HTTPException(404, f"no area with code {code}")
    run = conn.execute("SELECT * FROM inventory_runs WHERE %(tag)s IN ('latest', version_tag) ORDER BY id DESC LIMIT 1",
                       {"tag": tag}).fetchone()
    if not run:
        raise HTTPException(404, f"no inventory run '{tag}'")
    table = "carbon_passports" if run["is_published"] else "passport_values"
    rows = conn.execute(f"SELECT * FROM {table} WHERE inventory_run_id = %s AND spatial_unit_id = %s "
                        "AND (%s::int IS NULL OR year = %s) ORDER BY year", [run["id"], unit["id"], year, year]).fetchall()
    if not rows:
        raise HTTPException(404, f"run '{run['version_tag']}' has nothing for {code}" + (f" in {year}" if year else ""))
    return unit, run, rows


@app.get("/api/v1/passports/{code}")
def passport(conn: Conn, code: Code, year: int = 2025, run: RunTag = "latest") -> Passport:
    unit, found, [row] = _load(conn, code, run, year)
    components = conn.execute(
        "SELECT o.scope, o.gpc_sector, o.subsector, sum(coalesce(o.mass_t * g.gwp100, o.emissions_tco2e)) AS tco2e, "
        "min(o.data_tier) AS data_tier, array_agg(DISTINCT o.series_method) AS series_methods, "
        "bool_or(o.is_series_break) AS is_series_break, array_agg(DISTINCT o.source_ref) AS sources "
        "FROM activity_observations o LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %s "
        "LEFT JOIN point_source_districts p USING (point_source_id) "
        "JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, p.district_id) AND u.unit_type <> 'region' "
        "WHERE o.inventory_run_id = %s AND o.year = %s AND %s IN (u.id, u.parent_id) AND o.missing_reason IS NULL "
        "GROUP BY 1, 2, 3 ORDER BY 1, 4 DESC", [found["gwp_ar_version"], found["id"], year, unit["id"]]).fetchall()
    return Passport(**_figures(row), unit=unit, run=found, components=components, exclusions=row["exclusions_json"])


@app.get("/api/v1/passports/{code}/timeseries")
def timeseries(conn: Conn, code: Code, run: RunTag = "latest") -> TimeSeries:
    unit, found, rows = _load(conn, code, run)
    return TimeSeries(unit=unit, run=found, years=[_figures(r) for r in rows])
