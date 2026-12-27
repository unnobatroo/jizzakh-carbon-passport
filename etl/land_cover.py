"""District land cover from the Esri / Impact Observatory yearly maps, and tree loss from Hansen.

The maps are many gigabytes, so the snapshot is the table derived from them. `refresh` rebuilds it from the tiles.
The yearly maps describe cover only. Their year-to-year tree changes are mostly noise and never become a flux.
"""

import csv
import io
from concurrent.futures import ThreadPoolExecutor

from etl import boundaries, snapshots

COVER_FILE, FOREST_FILE = "land_cover.csv", "forest_hansen.csv"
ESRI = "https://io-10m-annual-lulc.s3.amazonaws.com/{}_{}.tif"
ESRI_TILES, YEARS = ("42S", "42T"), range(2017, 2026)
CLASSES = {1: "water", 2: "tree", 4: "wetland", 5: "crop", 7: "built", 8: "bare", 11: "grass"}  # 11 is rangeland
HANSEN = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/Hansen_GFC-2025-v1.13_{}_{}.tif"
HANSEN_TILES = ("40N_060E", "50N_060E")
WORLDCOVER = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{}_Map.tif"
WORLDCOVER_TILES = ("N39E066", "N39E069", "N42E066")
CANOPY_PCT = 30


def _csv(rows: list[dict]) -> bytes:
    text = io.StringIO()
    writer = csv.DictWriter(text, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()} for row in rows)
    return text.getvalue().encode()


def refresh() -> None:
    from etl import pixels  # needs the "satellite" libraries, which neither the API nor a stored run uses

    districts = dict(sorted(boundaries.polygons().items()))
    with ThreadPoolExecutor(8) as pool:
        cover = [(code, year, pool.submit(pixels.cover, g, year)) for code, g in districts.items() for year in YEARS]
        forest = [(code, pool.submit(pixels.forest, g)) for code, g in districts.items()]
        snapshots.save(COVER_FILE, ESRI.format("{42S,42T}", "{2017..2025}"), "CC BY 4.0 (Esri, Impact Observatory)",
                       _csv([{"soato": c, "year": y} | f.result() for c, y, f in cover]))
        snapshots.save(FOREST_FILE, HANSEN.format("{treecover2000,lossyear}", "{40N,50N}_060E") + " and " + WORLDCOVER,
                       "CC BY 4.0 (Hansen/UMD/Google/USGS/NASA; ESA WorldCover)",
                       _csv([{"soato": c} | {k: float(v) for k, v in f.result().items()} for c, f in forest]))


def cover() -> dict[tuple[str, int], dict[str, float]]:
    """Mapped hectares by class. HDX draws Jizzakh city at 31 km2 instead of 100, so its areas are far too small."""
    rows = csv.DictReader(io.StringIO(snapshots.read(COVER_FILE).decode()))
    return {(r["soato"], int(r["year"])): {k: float(v) for k, v in r.items() if k not in ("soato", "year")} for r in rows}


def forest() -> dict[str, dict[str, float]]:
    rows = csv.DictReader(io.StringIO(snapshots.read(FOREST_FILE).decode()))
    return {r["soato"]: {k: float(v) for k, v in r.items() if k != "soato"} for r in rows}


def standing(woods: dict[str, float], year: int) -> float:
    """Hectares of forest on 1 January. The mask is every hectare that has been forest since 2001, lost ones too."""
    return woods["mask"] - sum(woods[f"loss_{y}"] for y in range(2001, year))
