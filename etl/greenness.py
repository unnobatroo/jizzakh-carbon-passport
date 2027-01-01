"""Peak greenness (`ndvi_p90`) per district from Sentinel-2, computed on Google Earth Engine.

An indicator only: most greenness here is irrigated annual crops, so it never becomes a removal or enters a total.
Runs read the stored table. Rebuilding it is optional and needs a Google account and GEE_PROJECT_ID:
`uv run --env-file .env --group gee python -m etl.greenness`.
"""

import os
import sys
import time
from concurrent.futures import ThreadPoolExecutor

from etl import boundaries, snapshots

FILE = "ndvi_p90.csv"
SURFACE = "COPERNICUS/S2_SR_HARMONIZED"
YEARS = range(2019, 2026)  # Jizzakh has almost no surface reflectance scenes before 2019
CLEAR = 0.6  # Cloud Score+ threshold; Google suggests 0.50 to 0.65
SOURCE = (
    "Sentinel-2 surface reflectance: 90th percentile of the year's cloud-free NDVI, averaged over the whole district, "
    "water included. Indicator only"
)


def clear_ndvi(ee, geometry, year: int, collection: str = SURFACE):
    """Every cloud-free NDVI view of a year, as an image collection."""
    clouds = ee.ImageCollection("GOOGLE/CLOUD_SCORE_PLUS/V1/S2_HARMONIZED")
    scenes = ee.ImageCollection(collection).filterBounds(geometry).filterDate(f"{year}-01-01", f"{year + 1}-01-01")
    return scenes.linkCollection(clouds, ["cs_cdf"]).map(
        lambda image: image.updateMask(image.select("cs_cdf").gte(CLEAR)).normalizedDifference(["B8", "B4"])
    )


def district(ee, code: str, polygon: dict, year: int) -> dict:
    shape = ee.Geometry(polygon, None, False)
    views = clear_ndvi(ee, shape, year)
    p90 = views.reduce(ee.Reducer.percentile([90]))
    bands = ee.Image.cat([p90.rename("ndvi_p90"), views.count().rename("clear_views")])
    # shortcut: 20 m pixels, enough for a district mean (60 m reads 1 to 3% low); use 10 m if hexagons need it
    table = bands.reduceRegion(
        ee.Reducer.mean().combine(ee.Reducer.count(), sharedInputs=True),
        shape,
        20,
        "EPSG:32642",
        maxPixels=int(1e9),
        tileScale=4,
    )
    for wait in (20, 60, 120, None):  # a retry also resumes from what Google has cached
        try:
            got = table.getInfo()
            break
        except ee.EEException as e:
            if wait is None or not any(s in str(e) for s in ("Too many", "timed out")):
                raise
            time.sleep(wait)
    print(code, year, got, flush=True)
    return {
        "soato": code,
        "year": year,
        "ndvi_p90": f"{got['ndvi_p90_mean']:.4f}",
        "clear_views": got["clear_views_mean"],
        "seen_ha": got["ndvi_p90_count"] * 0.04,
    }


def refresh() -> None:
    project = os.environ.get("GEE_PROJECT_ID")
    if not project:
        sys.exit("GEE_PROJECT_ID is not set. The stored greenness table stays in use.")
    import ee

    ee.Initialize(project=project)

    with ThreadPoolExecutor(8) as pool:
        jobs = [pool.submit(district, ee, c, g, y) for c, g in sorted(boundaries.polygons().items()) for y in YEARS]
        snapshots.save(
            FILE,
            f"https://developers.google.com/earth-engine/datasets/catalog/{SURFACE.replace('/', '_')}",
            "Copernicus Sentinel data terms; Cloud Score+ CC BY 4.0 (Google)",
            snapshots.to_csv([j.result() for j in jobs]),
        )


def load() -> dict[tuple[str, int], tuple[float, float]]:
    """District mean and the hectares behind it, by SOATO code and year."""
    return {
        (row["soato"], int(row["year"])): (float(row["ndvi_p90"]), float(row["seen_ha"]))
        for row in snapshots.rows(FILE)
    }


if __name__ == "__main__":
    refresh()
