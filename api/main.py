"""Read-only passport API: `uvicorn api.main:app`. Interactive docs at /docs."""

from collections import defaultdict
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
from api.queries import (
    COMPONENTS,
    GRID_FACTORS,
    OUTLINES,
    PARTS,
    POINT_SOURCES,
    figures,
    find_run,
    load,
    passport_rows,
    series_notes,
)
from etl import cement, workbook, workbook_words, workings
from etl.seed import database_url, load_factors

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
    with psycopg.connect(database_url(), row_factory=dict_row, prepare_threshold=None) as conn:
        conn.read_only = True
        yield conn


def tidy(value: float) -> float:
    """Without the noise of adding districts up, so that one number reads the same in every row: 258900, not 258899.99999999997."""
    return float(f"{value:.12g}")


Conn = Annotated[psycopg.Connection, Depends(connection)]
Code = Annotated[
    str, Path(pattern=r"^\d{4,10}$", description="SOATO code: 1708 for the region, seven digits for a district")
]
Year = Annotated[int, Query(ge=1, le=9999)]
RunTag = Annotated[
    str, Query(pattern=r"^[\w.-]+$", description="A run's version tag, or 'latest'. Check is_published in the answer.")
]


def add_steps(calculation: dict, factors: workings.Factors, subsector: str, year: int, district: str | None) -> None:
    """Adds the steps behind a calculation, when they still give its tonnes."""
    c = calculation
    steps = workings.working(factors, subsector, c["gas"], year, district, c["plant"])
    region_activity = c["region_activity"] if c["shared_by"] else None
    if steps and workings.still_give(steps, subsector, c["activity_value"], region_activity, c["tco2e"], c["gwp100"]):
        c["quantity"] = [asdict(s) | {"value": tidy(s.value)} for s in steps.quantity]
        c["rate"] = [asdict(s) | {"value": tidy(s.value)} for s in steps.rate]
    c["region_activity"] = c["region_activity"] and tidy(c["region_activity"])


@app.get("/api/v1/passports/{code}")
def passport(conn: Conn, code: Code, year: Year = 2025, run: RunTag = "latest") -> Passport:
    unit, found, [row] = load(conn, code, run, year)
    components = conn.execute(
        COMPONENTS, {"ar": found["gwp_ar_version"], "run": found["id"], "year": year, "unit": unit["id"]}
    ).fetchall()
    factors = load_factors(conn, year)
    district = code if unit["unit_type"] == "district" else None
    for component in components:
        for calculation in component["calculations"]:
            add_steps(calculation, factors, component["subsector"], year, district)
    road = sum(c["tco2e"] for c in components if c["subsector"] == "road")
    overlap = {
        "subsector": "road",
        "up_to_tco2e": road * factors["road_cng_share", None]["value"],
        "reason": "Gas-fuelled cars are in the road figure. Their fuel may also be in the gas statistics, if those include "
        "filling stations. The sources conflict, so nothing is subtracted and the ranges do not cover it",
    }
    return Passport(
        **figures(row),
        unit=unit,
        run=found,
        components=components,
        exclusions=row["exclusions_json"],
        possible_overlaps=[overlap] if road else [],
    )


@app.get("/api/v1/passports/{code}/timeseries")
def timeseries(conn: Conn, code: Code, run: RunTag = "latest") -> TimeSeries:
    unit, found, rows = load(conn, code, run)
    notes = series_notes(conn, found["id"])[unit["id"]]
    return TimeSeries(unit=unit, run=found, years=[figures(row) for row in rows], notes=notes)


@app.get("/api/v1/passports")
def overview(conn: Conn, run: RunTag = "latest") -> Overview:
    found = find_run(conn, run)
    this_run = {"ar": found["gwp_ar_version"], "run": found["id"]}
    parts = defaultdict(list)
    for part in conn.execute(PARTS, this_run):
        parts[part["unit_id"], part["year"]].append(part)
    years = defaultdict(list)
    for row in passport_rows(conn, found):
        unit_id = row["spatial_unit_id"]
        years[unit_id].append(figures(row) | {"parts": parts[unit_id, row["year"]]})
    notes = series_notes(conn, found["id"])
    units = conn.execute(
        "SELECT * FROM spatial_units WHERE id = ANY(%s) ORDER BY unit_type DESC, name_en", [list(years)]
    ).fetchall()
    return Overview(
        run=found,
        grid_factor=conn.execute(GRID_FACTORS, this_run).fetchall(),
        units=[MapUnit(unit=unit, run=found, years=years[unit["id"]], notes=notes[unit["id"]]) for unit in units],
    )


@app.get("/api/v1/point-sources")
def point_sources(conn: Conn, run: RunTag = "latest") -> list[PointSource]:
    found = find_run(conn, run)
    return conn.execute(POINT_SOURCES, {"run": found["id"], "ar": found["gwp_ar_version"]}).fetchall()


@app.get("/api/v1/workbook.xlsx", response_class=Response)
def workbook_file(conn: Conn, run: RunTag = "latest", lang: workbook_words.Lang = "ru") -> Response:
    """The whole calculation in Excel, in Russian or English, as live formulas over the numbers the sources print."""
    found = find_run(conn, run)
    try:
        book = workbook.build(conn, found, lang)
    except workbook.OutdatedRun as error:
        raise HTTPException(
            409, f"run '{error}' rests on earlier factors or sources: its workbook can no longer be made"
        ) from error
    return Response(
        book,
        media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
        headers={
            "Content-Disposition": f'attachment; filename="jizzakh-carbon-passport-{found["version_tag"]}-{lang}.xlsx"'
        },
    )


@app.get("/api/v1/names")
def names(conn: Conn, lang: workbook_words.Lang = "ru") -> dict[str, Any]:
    """What the site, the workbook and the notebook call each thing, the formulas they show, and where each factor is printed."""
    printed = [row["source_ref"] for row in conn.execute("SELECT DISTINCT source_ref FROM emission_factors")]
    references = [*printed, cement.DEFAULT_SOURCE, cement.GRID_SOURCE]
    return workbook_words.NAMES[lang] | {"citations": {ref: workbook_words.citation(ref, lang) for ref in references}}


@app.get("/api/v1/layers/geojson")
def districts_geojson(conn: Conn, run: RunTag = "latest") -> dict[str, Any]:
    """District outlines of the run's boundary set. Figures come from /passports, joined on `code`."""
    rows = conn.execute(OUTLINES, {"boundaries": find_run(conn, run)["boundary_set"]}).fetchall()
    features = [{"type": "Feature", "geometry": row.pop("geometry"), "properties": row} for row in rows]
    return {"type": "FeatureCollection", "features": features}


# The built map, when there is one: `npm run build` in web/. Mounted last, so it never hides the API.
if (WEB := FilePath(__file__).parents[1] / "web" / "dist").is_dir():
    app.mount("/", StaticFiles(directory=WEB, html=True))
