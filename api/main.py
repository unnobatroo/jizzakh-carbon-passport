"""Read-only passport API: `uvicorn api.main:app`. Interactive docs at /docs."""

import os
from collections.abc import Callable, Iterator
from dataclasses import asdict
from datetime import datetime
from pathlib import Path as FilePath
from typing import Annotated, Any, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row
from pydantic import BaseModel

from etl import cement, workbook, workings
from etl.seed import DEFAULT_DATABASE_URL, load_factors

app = FastAPI(title="Jizzakh carbon passport", version="0.1.0")
app.add_middleware(GZipMiddleware)


@app.middleware("http")
async def cache(request: Request, call_next: Callable) -> Response:
    """A run never changes, so a shared cache may keep an answer until the next deployment."""
    response = await call_next(request)
    if request.url.path.startswith("/api/") and response.status_code == 200:
        response.headers["Cache-Control"] = "public, max-age=0, s-maxage=86400"
    return response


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
    ndvi_p90: float | None  # peak greenness: an indicator, never an uptake
    biomass_stock_tc: float | None
    tier_breakdown_pct: dict[Literal["1", "2", "3"], float]


class FactorUsed(BaseModel):
    value: float
    unit: str
    source_ref: str
    is_placeholder_default: bool


class Step(BaseModel):
    """One number and what to do with the result so far, starting from 1. `file` or `source_ref` says where it is printed."""
    op: Literal["x", "/", "+", "-", "min"]
    name: str
    value: float
    unit: str
    year: int
    file: str | None
    source_ref: str | None
    is_default: bool  # an IPCC default that waits for a national value


class Calculation(BaseModel):
    """How one gas was worked out: quantity = region_activity; x this area's share = activity_value; x factor or rate x gwp100 = tco2e."""
    gas: str
    plant: str | None
    quantity: list[Step] = []  # empty when a file states the amount
    rate: list[Step] = []  # in place of the factor, when it takes several steps
    activity_value: float | None
    activity_unit: str | None
    region_activity: float | None
    shared_by: str | None
    factor: FactorUsed | None  # null when one multiplication does not give the result
    gwp100: float | None
    tco2e: float


class SourceFile(BaseModel):
    source_key: str
    url: str
    licence: str | None
    retrieved_at: datetime


class Component(BaseModel):
    scope: str
    gpc_sector: str
    subsector: str
    tco2e: float
    data_tier: int
    series_methods: list[str]
    is_series_break: bool
    sources: list[str]
    files: list[SourceFile]
    calculations: list[Calculation]


class Exclusion(BaseModel):
    districts: list[str]
    reason: str
    scope: str | None = None
    sector: str | None = None
    subsector: str | None = None
    gas: str | None = None


class Overlap(BaseModel):
    """Emissions that may be in two rows at once. Listed, never subtracted."""
    subsector: str
    up_to_tco2e: float
    reason: str


class Passport(Figures):
    unit: Unit
    run: Run
    components: list[Component]
    exclusions: list[Exclusion]
    possible_overlaps: list[Overlap]


class SeriesNote(BaseModel):
    """Why a line steps, when the reason is the data or a plant and not a policy."""
    kind: Literal["series_break", "assumed_output", "estimated_output", "kiln_opened", "kiln_stopped"]
    year: int
    year_to: int
    scopes: list[str]
    subsectors: list[str]
    plant: str | None


class Part(BaseModel):
    """A slice of one figure: a sector, cement on its own, or a kind of land use."""
    scope: Literal["scope_1", "scope_2", "lulucf"]
    part: str
    tco2e: float
    low: float
    high: float


class MapYear(Figures):
    parts: list[Part]


class TimeSeries(BaseModel):
    unit: Unit
    run: Run
    years: list[Figures]
    notes: list[SeriesNote]


class MapUnit(TimeSeries):
    years: list[MapYear]


class GridFactor(BaseModel):
    year: int
    t_per_mwh: float


class Overview(BaseModel):
    """Every area and year of one run, for the map and the district list."""
    run: Run
    grid_factor: list[GridFactor]
    units: list[MapUnit]


class PointSourceYear(BaseModel):
    year: int
    scope1_tco2e: float
    scope2_tco2e: float
    cement_t: float | None
    data_tier: Literal[1, 2, 3]


class PointSource(BaseModel):
    """A plant or site. One without any figure has a reason and no years; it must never be shown as zero."""
    name: str
    kind: Literal["cement", "lime", "glass", "vehicles", "bricks", "heat", "dump", "compressor", "solar"]
    missing_reason: str | None
    link: str | None  # where its evidence is shown, when it may not be copied here
    legal_name: str | None
    district_code: str
    district_basis: str
    lon: float
    lat: float
    commissioning_year: int | None
    source_ref: str
    years: list[PointSourceYear]


def connection() -> Iterator[psycopg.Connection]:
    # A connection pooler hands each transaction to another server, so nothing may be prepared.
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL), row_factory=dict_row, prepare_threshold=None) as conn:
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


def _run(conn: psycopg.Connection, tag: str) -> dict:
    run = conn.execute("SELECT * FROM inventory_runs WHERE %(tag)s IN ('latest', version_tag) ORDER BY id DESC LIMIT 1",
                       {"tag": tag}).fetchone()
    if not run:
        raise HTTPException(404, f"no inventory run '{tag}'")
    return run


# shortcut: an assumed output is recognised by its evidence text; give observations a flag when a second plant needs one.
NOTES = """
WITH obs AS (
    SELECT u.id AS district_id, u.parent_id, o.year, o.scope, o.subsector, o.mass_t, o.is_series_break, o.series_method, o.source_ref, s.name AS plant,
           lag(o.mass_t) OVER (PARTITION BY o.point_source_id, o.scope, o.subsector ORDER BY o.year) AS before
    FROM activity_observations o
    LEFT JOIN point_source_districts p USING (point_source_id) LEFT JOIN point_sources s ON s.id = o.point_source_id
    JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, p.district_id) AND u.unit_type = 'district'
    WHERE o.inventory_run_id = %(run)s AND o.missing_reason IS NULL
), kinds AS (
    SELECT 'series_break' AS kind, * FROM obs WHERE is_series_break
    UNION ALL SELECT 'assumed_output', * FROM obs WHERE plant IS NOT NULL AND source_ref LIKE '%%Mean of 2021-2023%%'
    UNION ALL SELECT 'estimated_output', * FROM obs WHERE plant IS NOT NULL AND series_method = 'spliced_surrogate' AND mass_t > 0
    UNION ALL SELECT 'kiln_opened', * FROM obs WHERE subsector = 'cement_process' AND before = 0 AND mass_t > 0
    UNION ALL SELECT 'kiln_stopped', * FROM obs WHERE subsector = 'cement_process' AND before > 0 AND mass_t = 0
)
SELECT unit_id, kind, min(year) AS year, max(year) AS year_to,
       -- A kiln that opens or stops moves the plant's electricity too.
       CASE WHEN kind LIKE 'kiln%%' THEN ARRAY['scope_1', 'scope_2'] ELSE array_agg(DISTINCT scope) END AS scopes,
       array_agg(DISTINCT subsector) AS subsectors, plant
FROM kinds CROSS JOIN LATERAL (VALUES (district_id), (parent_id)) m (unit_id)
GROUP BY unit_id, kind, plant, CASE WHEN kind LIKE '%%_output' THEN 0 ELSE year END ORDER BY 1, 3
"""


def _notes(conn: psycopg.Connection, run_id: int) -> dict[int, list[dict]]:
    found: dict[int, list[dict]] = {}
    for row in conn.execute(NOTES, {"run": run_id}).fetchall():
        found.setdefault(row["unit_id"], []).append(row)
    return found


def _load(conn: psycopg.Connection, code: str, tag: str, year: int | None = None) -> tuple[dict, dict, list[dict]]:
    unit = conn.execute("SELECT * FROM spatial_units WHERE code = %s", [code]).fetchone()
    if not unit:
        raise HTTPException(404, f"no area with code {code}")
    run = _run(conn, tag)
    table = "carbon_passports" if run["is_published"] else "passport_values"
    rows = conn.execute(f"SELECT p.*, l.ndvi_p90 FROM {table} p LEFT JOIN land_cover_metrics l USING (inventory_run_id, spatial_unit_id, year) "
                        "WHERE inventory_run_id = %s AND spatial_unit_id = %s "
                        "AND (%s::int IS NULL OR year = %s) ORDER BY year", [run["id"], unit["id"], year, year]).fetchall()
    if not rows:
        raise HTTPException(404, f"run '{run['version_tag']}' has nothing for {code}" + (f" in {year}" if year else ""))
    return unit, run, rows


COMPONENTS = """
WITH obs AS (
    SELECT u.id AS district_id, u.parent_id, s.name AS plant, o.*, coalesce(o.mass_t * g.gwp100, o.emissions_tco2e) AS tco2e, g.gwp100
    FROM activity_observations o LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %(ar)s
    LEFT JOIN point_source_districts p USING (point_source_id) LEFT JOIN point_sources s ON s.id = o.point_source_id
    JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, p.district_id) AND u.unit_type <> 'region'
    WHERE o.inventory_run_id = %(run)s AND o.year = %(year)s AND o.missing_reason IS NULL
), here AS (
    SELECT * FROM obs WHERE %(unit)s IN (district_id, parent_id)
), regional AS (
    SELECT scope, subsector, gas, sum(activity_value) AS activity FROM obs WHERE allocation_method IS NOT NULL GROUP BY 1, 2, 3
), by_gas AS (
    SELECT scope, subsector, gas, emission_factor_id, sum(activity_value) AS activity, min(activity_unit) AS unit,
           min(allocation_method) AS shared_by, max(plant) AS plant, sum(mass_t) AS mass, min(gwp100) AS gwp100, sum(tco2e) AS tco2e
    FROM here GROUP BY 1, 2, 3, 4, point_source_id
), calculations AS (
    SELECT scope, subsector, jsonb_agg(jsonb_build_object(
        'gas', b.gas, 'plant', b.plant, 'activity_value', b.activity, 'activity_unit', b.unit, 'region_activity', r.activity, 'shared_by', b.shared_by,
        'gwp100', b.gwp100, 'tco2e', b.tco2e,
        'factor', CASE WHEN abs(b.activity * f.value - b.mass) <= 0.001 * abs(b.mass) THEN jsonb_build_object(
            'value', f.value, 'unit', f.unit, 'source_ref', f.source_ref, 'is_placeholder_default', f.is_placeholder_default) END
        ) ORDER BY abs(b.tco2e) DESC) AS calculations
    FROM by_gas b LEFT JOIN regional r USING (scope, subsector, gas) LEFT JOIN emission_factors f ON f.id = b.emission_factor_id GROUP BY 1, 2
)
SELECT h.scope, h.gpc_sector, h.subsector, sum(h.tco2e) AS tco2e, min(h.data_tier) AS data_tier,
       array_agg(DISTINCT h.series_method) AS series_methods, bool_or(h.is_series_break) AS is_series_break,
       array_agg(DISTINCT h.source_ref) AS sources, c.calculations,
       coalesce(jsonb_agg(DISTINCT jsonb_build_object('source_key', s.source_key, 'url', s.url, 'licence', s.licence, 'retrieved_at', s.retrieved_at))
                FILTER (WHERE s.id IS NOT NULL), '[]') AS files
FROM here h JOIN calculations c USING (scope, subsector) LEFT JOIN source_snapshots s ON s.id = h.snapshot_id
GROUP BY h.scope, h.gpc_sector, h.subsector, c.calculations ORDER BY h.scope, abs(sum(h.tco2e)) DESC
"""

# Ranges are added as in the view passport_values: linearly within a subsector, in quadrature between them.
PARTS = """
WITH by_subsector AS (
SELECT m.unit_id, o.year, o.scope, CASE WHEN o.subsector LIKE 'cement%%' THEN 'cement' WHEN o.scope = 'scope_1' THEN o.gpc_sector ELSE o.subsector END AS part,
       sum(v.e) AS e,
       sum(abs(v.e) * CASE WHEN o.scope = 'lulucf' THEN r.low ELSE least(r.low, 100) END / 100) AS lo, sum(abs(v.e) * r.high / 100) AS hi
FROM activity_observations o LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %(ar)s
LEFT JOIN point_source_districts p USING (point_source_id)
JOIN spatial_units u ON u.id = coalesce(o.spatial_unit_id, p.district_id) AND u.unit_type <> 'region'
CROSS JOIN LATERAL (VALUES (u.id, coalesce(o.allocation_uncertainty_pct, 0)), (u.parent_id, 0)) m (unit_id, share_pct)
CROSS JOIN LATERAL (SELECT coalesce(o.mass_t * g.gwp100, o.emissions_tco2e) AS e) v
CROSS JOIN LATERAL (SELECT sqrt(o.uncertainty_low_pct ^ 2 + m.share_pct ^ 2) AS low, sqrt(o.uncertainty_high_pct ^ 2 + m.share_pct ^ 2) AS high) r
WHERE o.inventory_run_id = %(run)s AND o.missing_reason IS NULL
GROUP BY m.unit_id, o.year, o.scope, part, o.gpc_sector, o.subsector
)
SELECT unit_id, year, scope, part, sum(e) AS tco2e, sum(e) - sqrt(sum(lo * lo)) AS low, sum(e) + sqrt(sum(hi * hi)) AS high
FROM by_subsector GROUP BY 1, 2, 3, 4 HAVING sum(e) <> 0 ORDER BY 1, 2, 3, 4
"""


@app.get("/api/v1/passports/{code}")
def passport(conn: Conn, code: Code, year: int = 2025, run: RunTag = "latest") -> Passport:
    unit, found, [row] = _load(conn, code, run, year)
    components = conn.execute(COMPONENTS, {"ar": found["gwp_ar_version"], "run": found["id"], "year": year, "unit": unit["id"]}).fetchall()
    factors = load_factors(conn, year)
    for component in components:
        for c in component["calculations"]:
            steps = workings.working(factors, component["subsector"], c["gas"], year, code if unit["unit_type"] == "district" else None, c["plant"])
            region_activity = c["region_activity"] if c["shared_by"] else None
            if steps and workings.still_give(steps, component["subsector"], c["activity_value"], region_activity, c["tco2e"], c["gwp100"]):
                c |= {"quantity": [asdict(s) for s in steps.quantity], "rate": [asdict(s) for s in steps.rate]}
    road = sum(c["tco2e"] for c in components if c["subsector"] == "road")
    overlap = {"subsector": "road", "up_to_tco2e": road * factors["road_cng_share", None]["value"],
               "reason": "Gas-fuelled cars are in the road figure. Their fuel may also be in the gas statistics, if those include "
                         "filling stations. The sources conflict, so nothing is subtracted and the ranges do not cover it"}
    return Passport(**_figures(row), unit=unit, run=found, components=components, exclusions=row["exclusions_json"],
                    possible_overlaps=[overlap] if road else [])


@app.get("/api/v1/passports/{code}/timeseries")
def timeseries(conn: Conn, code: Code, run: RunTag = "latest") -> TimeSeries:
    unit, found, rows = _load(conn, code, run)
    return TimeSeries(unit=unit, run=found, years=[_figures(r) for r in rows], notes=_notes(conn, found["id"]).get(unit["id"], []))


@app.get("/api/v1/passports")
def overview(conn: Conn, run: RunTag = "latest") -> Overview:
    found = _run(conn, run)
    table, notes = "carbon_passports" if found["is_published"] else "passport_values", _notes(conn, found["id"])
    parts: dict[tuple[int, int], list[dict]] = {}
    for part in conn.execute(PARTS, {"ar": found["gwp_ar_version"], "run": found["id"]}).fetchall():
        parts.setdefault((part["unit_id"], part["year"]), []).append(part)
    years: dict[int, list[dict]] = {}
    for row in conn.execute(f"SELECT p.*, l.ndvi_p90 FROM {table} p LEFT JOIN land_cover_metrics l USING (inventory_run_id, spatial_unit_id, year) "
                            "WHERE inventory_run_id = %s ORDER BY year", [found["id"]]).fetchall():
        years.setdefault(row["spatial_unit_id"], []).append(_figures(row) | {"parts": parts.get((row["spatial_unit_id"], row["year"]), [])})
    units = conn.execute("SELECT * FROM spatial_units WHERE id = ANY(%s) ORDER BY unit_type DESC, name_en", [list(years)]).fetchall()
    grid = conn.execute("SELECT DISTINCT o.year, f.value AS t_per_mwh FROM activity_observations o JOIN emission_factors f ON f.id = o.emission_factor_id "
                        "WHERE o.inventory_run_id = %s AND o.subsector = 'grid_electricity' ORDER BY o.year", [found["id"]]).fetchall()
    return Overview(run=found, grid_factor=grid, units=[MapUnit(unit=u, run=found, years=years[u["id"]], notes=notes.get(u["id"], [])) for u in units])


@app.get("/api/v1/point-sources")
def point_sources(conn: Conn, run: RunTag = "latest") -> list[PointSource]:
    return conn.execute(
        "SELECT p.name, p.legal_name, p.subsector AS kind, y.reason AS missing_reason, p.external_ids->>'link' AS link, d.code AS district_code, pd.basis AS district_basis, ST_X(p.geom) AS lon, ST_Y(p.geom) AS lat, "
        "p.commissioning_year, p.source_ref, y.years "
        "FROM point_sources p JOIN point_source_districts pd ON pd.point_source_id = p.id JOIN spatial_units d ON d.id = pd.district_id "
        "JOIN (SELECT point_source_id, CASE WHEN bool_and(reason IS NOT NULL) THEN max(reason) END AS reason, "
        "      coalesce(jsonb_agg(jsonb_build_object('year', year, 'scope1_tco2e', s1, 'scope2_tco2e', s2, 'cement_t', cement, 'data_tier', tier) "
        "                         ORDER BY year) FILTER (WHERE reason IS NULL), '[]') AS years "
        "      FROM (SELECT point_source_id, year, CASE WHEN bool_and(missing_reason IS NOT NULL) THEN max(missing_reason) END AS reason, coalesce(sum(coalesce(mass_t * gwp100, emissions_tco2e)) FILTER (WHERE scope = 'scope_1'), 0) AS s1, "
        "            coalesce(sum(coalesce(mass_t * gwp100, emissions_tco2e)) FILTER (WHERE scope = 'scope_2'), 0) AS s2, "
        "            max(activity_value) FILTER (WHERE activity_unit = 't cement') AS cement, min(data_tier) FILTER (WHERE missing_reason IS NULL) AS tier "
        "            FROM activity_observations o LEFT JOIN gwp_values g ON g.gas = o.gas AND g.gwp_ar_version = %(ar)s "
        "            WHERE inventory_run_id = %(id)s GROUP BY 1, 2) by_year GROUP BY 1) y ON y.point_source_id = p.id "
        "ORDER BY p.name", {"id": (found := _run(conn, run))["id"], "ar": found["gwp_ar_version"]}).fetchall()


@app.get("/api/v1/workbook.xlsx", response_class=Response)
def workbook_file(conn: Conn, run: RunTag = "latest", lang: workbook.Lang = "ru") -> Response:
    """The whole calculation in Excel, in Russian or English, as live formulas over the numbers the sources print."""
    found = _run(conn, run)
    try:
        book = workbook.build(conn, found, lang)
    except workbook.OutdatedRun as error:
        raise HTTPException(409, f"run '{error}' rests on earlier factors or sources: its workbook can no longer be made") from error
    return Response(book, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="jizzakh-carbon-passport-{found["version_tag"]}-{lang}.xlsx"'})


@app.get("/api/v1/names")
def names(conn: Conn, lang: workbook.Lang = "ru") -> dict[str, Any]:
    """What the site, the workbook and the notebook call each thing, the formulas they show, and where each factor is printed."""
    printed = conn.execute("SELECT DISTINCT source_ref FROM emission_factors").fetchall()
    return workbook.NAMES[lang] | {"citations": {f["source_ref"]: workbook.citation(f["source_ref"], lang) for f in [*printed, {"source_ref": cement.DEFAULT_SOURCE}, {"source_ref": cement.GRID_SOURCE}]}}


@app.get("/api/v1/layers/geojson")
def districts_geojson(conn: Conn, run: RunTag = "latest") -> dict[str, Any]:
    """District outlines of the run's boundary set. Figures come from /passports, joined on `code`."""
    rows = conn.execute(
        "SELECT u.code, u.name_en, ST_AsGeoJSON(v.geom, 4)::json AS geometry, "
        "ST_X(ST_PointOnSurface(v.geom)) AS lon, ST_Y(ST_PointOnSurface(v.geom)) AS lat "
        "FROM spatial_unit_versions v JOIN spatial_units u ON u.id = v.spatial_unit_id "
        "WHERE u.unit_type = 'district' AND v.boundary_set = %s AND v.valid_to IS NULL ORDER BY u.code", [_run(conn, run)["boundary_set"]]).fetchall()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": r.pop("geometry"), "properties": r} for r in rows]}


# The built map, when there is one: `npm run build` in web/. Mounted last, so it never hides the API.
if (WEB := FilePath(__file__).parents[1] / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
