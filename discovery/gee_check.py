"""Discovery check: is Dynamic World steadier than the Esri maps over Zomin's trees, and what is Sentinel-2 ndvi_p90?

    uv run --env-file .env --group gee python -m discovery.gee_check

Optional. Needs a Google account signed in with `earthengine authenticate` and GEE_PROJECT_ID in .env.
Nothing else in the repository imports this file. Writes results/gee_check.json.
"""

import json
import os
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from etl import boundaries, greenness, land_cover

ZOMIN = "1708218"
YEARS = range(2016, 2026)  # 2015 has 9 Dynamic World scenes over Zomin, all from the second half of the year
UTM = "EPSG:32642"
OUT = Path(__file__).parent / "results/gee_check.json"


def main() -> None:
    project = os.environ.get("GEE_PROJECT_ID")
    if not project:
        sys.exit("GEE_PROJECT_ID is not set, so the Earth Engine check is skipped.")
    import ee

    ee.Initialize(project=project)
    zomin = ee.Geometry(boundaries.polygons()[ZOMIN], None, False)
    hectares = ee.Image.pixelArea().divide(1e4)
    hansen = ee.Image("UMD/hansen/global_forest_change_2025_v1_13")
    dense = hansen.select("treecover2000").gt(land_cover.CANOPY_PCT)
    lost = hansen.select("loss").eq(1)
    # The same fixed forest as etl/land_cover.py: Hansen and WorldCover 2021 agree, and Hansen saw no loss.
    forest = dense.And(ee.Image("ESA/WorldCover/v200/2021").select("Map").eq(10)).And(lost.Not())

    def scenes(collection: str, year: int):
        return ee.ImageCollection(collection).filterBounds(zomin).filterDate(f"{year}-01-01", f"{year + 1}-01-01")

    def reduce(image, reducer, scale: int = 10) -> dict[str, float]:
        return image.reduceRegion(reducer, zomin, scale, UTM, maxPixels=int(1e9), tileScale=4).getInfo()

    def areas(masks: dict) -> dict[str, float]:
        bands = ee.Image.cat([hectares.updateMask(m).rename(k) for k, m in masks.items()])
        return {k: round(v or 0, 1) for k, v in reduce(bands, ee.Reducer.sum()).items()}

    def label(year: int):
        """Most frequent class from April to October, which avoids snow and leafless trees."""
        season = ee.Filter.calendarRange(4, 10, "month")
        return scenes("GOOGLE/DYNAMICWORLD/V1", year).filter(season).select("label").mode()

    def trees(year: int) -> dict[str, float]:
        now = label(year)
        tree = now.eq(1)
        out = {
            "tree": tree,
            "shrub": now.eq(5),
            "grass": now.eq(2),
            "mapped": now.mask(),
            "forest_seen_as_tree": tree.And(forest),
            "forest_seen_as_shrub": now.eq(5).And(forest),
        }
        if year + 1 in YEARS:
            after = label(year + 1).eq(1)
            out |= {
                "loss_to_next": tree.And(after.Not()),
                "gain_to_next": tree.Not().And(after),
                "loss_to_next_in_forest": tree.And(after.Not()).And(forest),
            }
        return areas(out)

    def ndvi(year: int, collection: str) -> dict[str, float]:
        clear_scenes = greenness.clear_ndvi(ee, zomin, year, collection)
        p90 = clear_scenes.reduce(ee.Reducer.percentile([90]))
        bands = ee.Image.cat(
            [
                p90.rename("district"),
                p90.updateMask(forest).rename("forest"),
                clear_scenes.count().rename("clear_views"),
            ]
        )
        # shortcut: 20 m pixels, enough for a district mean; use 10 m if hexagons need it
        return {k: round(v, 3) for k, v in reduce(bands, ee.Reducer.mean(), 20).items()}

    with ThreadPoolExecutor(4) as pool:
        cover = {y: pool.submit(trees, y) for y in YEARS}
        toa = {y: pool.submit(ndvi, y, "COPERNICUS/S2_HARMONIZED") for y in YEARS}
        # Surface reflectance is nearly absent here before 2019
        surface = {y: pool.submit(ndvi, y, "COPERNICUS/S2_SR_HARMONIZED") for y in YEARS if y >= 2019}
        reference = pool.submit(
            areas, {"canopy_over_30pct_2000": dense, "loss_2001_2025": lost, "fixed_forest": forest}
        )
        result = {
            "hansen_ha": reference.result(),
            "dynamic_world_ha": {y: f.result() for y, f in cover.items()},
            "ndvi_p90_top_of_atmosphere": {y: f.result() for y, f in toa.items()},
            "ndvi_p90_surface_reflectance": {y: f.result() for y, f in surface.items()},
        }
    OUT.write_text(json.dumps(result, indent=1) + "\n", encoding="utf-8")

    esri = land_cover.cover()
    print("hansen", result["hansen_ha"])
    print("year   esri tree   dw tree  dw shrub   dw loss to next   ndvi toa   ndvi surface")
    for y in YEARS:
        dw = result["dynamic_world_ha"][y]
        print(
            y,
            *(
                f"{v:>10}"
                for v in (
                    esri.get((ZOMIN, y), {}).get("tree", "-"),
                    dw["tree"],
                    dw["shrub"],
                    dw.get("loss_to_next", "-"),
                    result["ndvi_p90_top_of_atmosphere"][y]["district"],
                    result["ndvi_p90_surface_reflectance"].get(y, {}).get("district", "-"),
                )
            ),
        )


if __name__ == "__main__":
    main()
