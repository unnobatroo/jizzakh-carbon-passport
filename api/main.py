"""Read-only passport API: `uvicorn api.main:app`. Interactive docs at /docs."""

import os
from collections.abc import Callable, Iterator
from dataclasses import asdict
from pathlib import Path as FilePath
from typing import Annotated, Any

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Path, Query, Request, Response
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.staticfiles import StaticFiles
from psycopg.rows import dict_row

from api.answers import MapUnit, Overview, Passport, PointSource, TimeSeries
from api.queries import COMPONENTS, PARTS, figures, find_run, load, series_notes
from etl import cement, workbook, workbook_words, workings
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


def connection() -> Iterator[psycopg.Connection]:
    # A connection pooler hands each transaction to another server, so nothing may be prepared.
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL), row_factory=dict_row, prepare_threshold=None) as conn:
        conn.read_only = True
        yield conn


def tidy(value: float) -> float:
    """Without the noise of adding districts up, so that one number reads the same in every row: 258900, not 258899.99999999997."""
    return float(f"{value:.12g}")


Conn = Annotated[psycopg.Connection, Depends(connection)]
Code = Annotated[str, Path(pattern=r"^\d{4,10}$", description="SOATO code: 1708 for the region, seven digits for a district")]
Year = Annotated[int, Query(ge=1, le=9999)]
RunTag = Annotated[str, Query(pattern=r"^[\w.-]+$", description="A run's version tag, or 'latest'. Check is_published in the answer.")]


@app.get("/api/v1/passports/{code}")
def passport(conn: Conn, code: Code, year: Year = 2025, run: RunTag = "latest") -> Passport:
    unit, found, [row] = load(conn, code, run, year)
    components = conn.execute(COMPONENTS, {"ar": found["gwp_ar_version"], "run": found["id"], "year": year, "unit": unit["id"]}).fetchall()
    factors = load_factors(conn, year)
    for component in components:
        for c in component["calculations"]:
            steps = workings.working(factors, component["subsector"], c["gas"], year, code if unit["unit_type"] == "district" else None, c["plant"])
            region_activity = c["region_activity"] if c["shared_by"] else None
            if steps and workings.still_give(steps, component["subsector"], c["activity_value"], region_activity, c["tco2e"], c["gwp100"]):
                c |= {key: [asdict(s) | {"value": tidy(s.value)} for s in part] for key, part in (("quantity", steps.quantity), ("rate", steps.rate))}
            c["region_activity"] = c["region_activity"] and tidy(c["region_activity"])
    road = sum(c["tco2e"] for c in components if c["subsector"] == "road")
    overlap = {"subsector": "road", "up_to_tco2e": road * factors["road_cng_share", None]["value"],
               "reason": "Gas-fuelled cars are in the road figure. Their fuel may also be in the gas statistics, if those include "
                         "filling stations. The sources conflict, so nothing is subtracted and the ranges do not cover it"}
    return Passport(**figures(row), unit=unit, run=found, components=components, exclusions=row["exclusions_json"],
                    possible_overlaps=[overlap] if road else [])


@app.get("/api/v1/passports/{code}/timeseries")
def timeseries(conn: Conn, code: Code, run: RunTag = "latest") -> TimeSeries:
    unit, found, rows = load(conn, code, run)
    return TimeSeries(unit=unit, run=found, years=[figures(r) for r in rows], notes=series_notes(conn, found["id"]).get(unit["id"], []))


@app.get("/api/v1/passports")
def overview(conn: Conn, run: RunTag = "latest") -> Overview:
    found = find_run(conn, run)
    table, notes = "carbon_passports" if found["is_published"] else "passport_values", series_notes(conn, found["id"])
    parts: dict[tuple[int, int], list[dict]] = {}
    for part in conn.execute(PARTS, {"ar": found["gwp_ar_version"], "run": found["id"]}).fetchall():
        parts.setdefault((part["unit_id"], part["year"]), []).append(part)
    years: dict[int, list[dict]] = {}
    for row in conn.execute(f"SELECT p.*, l.ndvi_p90 FROM {table} p LEFT JOIN land_cover_metrics l USING (inventory_run_id, spatial_unit_id, year) "
                            "WHERE inventory_run_id = %s ORDER BY year", [found["id"]]).fetchall():
        years.setdefault(row["spatial_unit_id"], []).append(figures(row) | {"parts": parts.get((row["spatial_unit_id"], row["year"]), [])})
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
        "ORDER BY p.name", {"id": (found := find_run(conn, run))["id"], "ar": found["gwp_ar_version"]}).fetchall()


@app.get("/api/v1/workbook.xlsx", response_class=Response)
def workbook_file(conn: Conn, run: RunTag = "latest", lang: workbook_words.Lang = "ru") -> Response:
    """The whole calculation in Excel, in Russian or English, as live formulas over the numbers the sources print."""
    found = find_run(conn, run)
    try:
        book = workbook.build(conn, found, lang)
    except workbook.OutdatedRun as error:
        raise HTTPException(409, f"run '{error}' rests on earlier factors or sources: its workbook can no longer be made") from error
    return Response(book, media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
                    headers={"Content-Disposition": f'attachment; filename="jizzakh-carbon-passport-{found["version_tag"]}-{lang}.xlsx"'})


@app.get("/api/v1/names")
def names(conn: Conn, lang: workbook_words.Lang = "ru") -> dict[str, Any]:
    """What the site, the workbook and the notebook call each thing, the formulas they show, and where each factor is printed."""
    printed = conn.execute("SELECT DISTINCT source_ref FROM emission_factors").fetchall()
    return workbook_words.NAMES[lang] | {"citations": {f["source_ref"]: workbook_words.citation(f["source_ref"], lang) for f in [*printed, {"source_ref": cement.DEFAULT_SOURCE}, {"source_ref": cement.GRID_SOURCE}]}}


@app.get("/api/v1/layers/geojson")
def districts_geojson(conn: Conn, run: RunTag = "latest") -> dict[str, Any]:
    """District outlines of the run's boundary set. Figures come from /passports, joined on `code`."""
    rows = conn.execute(
        "SELECT u.code, u.name_en, ST_AsGeoJSON(v.geom, 4)::json AS geometry, "
        "ST_X(ST_PointOnSurface(v.geom)) AS lon, ST_Y(ST_PointOnSurface(v.geom)) AS lat "
        "FROM spatial_unit_versions v JOIN spatial_units u ON u.id = v.spatial_unit_id "
        "WHERE u.unit_type = 'district' AND v.boundary_set = %s AND v.valid_to IS NULL ORDER BY u.code", [find_run(conn, run)["boundary_set"]]).fetchall()
    return {"type": "FeatureCollection", "features": [
        {"type": "Feature", "geometry": r.pop("geometry"), "properties": r} for r in rows]}


# The built map, when there is one: `npm run build` in web/. Mounted last, so it never hides the API.
if (WEB := FilePath(__file__).parents[1] / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
