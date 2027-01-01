"""What a run stores about each area besides emissions: people, land cover, greenness and the carbon stock in trees.

Kept beside the emissions, never part of them.
"""

import psycopg

from etl import greenness, land_cover, siat
from etl.inputs import Inputs
from etl.shares import YEARS

LAND_COVER_NOTE = (
    "Esri yearly map; rangeland is stored as grass and includes shrubs. Loss: Hansen. "
    "Stock: forest standing at the end of the year x juniper stock, trees outside the mask not counted. "
    f"ndvi_p90, from 2019: {greenness.SOURCE}"
)


def write(conn: psycopg.Connection, run_id: int, data: Inputs) -> None:
    unit_ids = dict(conn.execute("SELECT code, id FROM spatial_units").fetchall())
    _write_population(conn, run_id, data, unit_ids)
    _write_land_cover(conn, run_id, data, unit_ids)


def _write_population(conn: psycopg.Connection, run_id: int, data: Inputs, unit_ids: dict[str, int]) -> None:
    population = data.tables["population"]
    by_unit = siat.on_current_boundaries(population.districts) | {siat.REGION: population.region}
    source = "SIAT 246, 1 January; Zomin and Zarbdor before 2018 on today's boundaries"
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO unit_indicators VALUES (%s, %s, %s, 'population', 'people', %s, NULL, %s, %s)",
            [
                [run_id, unit_ids[code], year, series[year] * 1000, data.table_id("population"), source]
                for code, series in by_unit.items()
                for year in YEARS
            ],
        )


def _greenness() -> dict[tuple[str, int], float]:
    """Peak greenness by area and year. The region is the average of its districts, weighted by area."""
    districts = greenness.load()
    ndvi = {key: value for key, (value, _) in districts.items()}
    for year in greenness.YEARS:
        seen = [v for (_, y), v in districts.items() if y == year]
        ndvi[siat.REGION, year] = sum(value * ha for value, ha in seen) / sum(ha for _, ha in seen)
    return ndvi


def _write_land_cover(conn: psycopg.Connection, run_id: int, data: Inputs, unit_ids: dict[str, int]) -> None:
    woods, stock = land_cover.forest(), data.factor("forest_stock_juniper")
    rows = {
        (code, year): hectares
        | {
            "loss": woods[code][f"loss_{year}"],
            "stock_tc": land_cover.standing(woods[code], year + 1) * stock,
        }
        for (code, year), hectares in land_cover.cover().items()
    }
    for year in land_cover.YEARS:
        districts = [row for (_, y), row in rows.items() if y == year]
        rows[siat.REGION, year] = {key: sum(row[key] for row in districts) for key in districts[0]}
    ndvi = _greenness()
    with conn.cursor() as cur:
        cur.executemany(
            "INSERT INTO land_cover_metrics (inventory_run_id, spatial_unit_id, year, tree_ha, grass_ha, wetland_ha, crop_ha, "
            "built_ha, water_ha, bare_ha, ndvi_p90, tree_to_non_tree_loss_ha, loss_evidence, biomass_stock_tc, snapshot_id, "
            "source_ref) VALUES (%(run)s, %(unit)s, %(year)s, %(tree)s, %(grass)s, %(wetland)s, %(crop)s, %(built)s, "
            "%(water)s, %(bare)s, %(ndvi)s, %(loss)s, 'hansen', %(stock_tc)s, %(snapshot)s, %(source)s)",
            [
                row
                | {
                    "run": run_id,
                    "unit": unit_ids[code],
                    "year": year,
                    "ndvi": ndvi.get((code, year)),
                    "snapshot": data.snapshot_ids[land_cover.COVER_FILE],
                    "source": LAND_COVER_NOTE,
                }
                for (code, year), row in rows.items()
            ],
        )
