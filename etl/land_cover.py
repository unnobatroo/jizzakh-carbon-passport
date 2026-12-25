"""District land cover from the Esri / Impact Observatory yearly maps, and tree loss from Hansen.

The maps are many gigabytes, so the snapshot is the table derived from them. `refresh` rebuilds it from the tiles.
The yearly maps describe cover only. Their year-to-year tree changes are mostly noise and never become a flux.
"""

import csv
import io
import os
from collections import Counter
from concurrent.futures import ThreadPoolExecutor

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask, geometry_window
from rasterio.warp import reproject, transform_geom

from etl import boundaries, snapshots

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")

COVER_FILE, FOREST_FILE = "land_cover.csv", "forest_hansen.csv"
ESRI = "https://io-10m-annual-lulc.s3.amazonaws.com/{}_{}.tif"
ESRI_TILES, YEARS = ("42S", "42T"), range(2017, 2026)
CLASSES = {1: "water", 2: "tree", 4: "wetland", 5: "crop", 7: "built", 8: "bare", 11: "grass"}  # 11 is rangeland
HANSEN = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/Hansen_GFC-2025-v1.13_{}_{}.tif"
HANSEN_TILES = ("40N_060E", "50N_060E")
WORLDCOVER = "https://esa-worldcover.s3.eu-central-1.amazonaws.com/v200/2021/map/ESA_WorldCover_10m_2021_v200_{}_Map.tif"
WORLDCOVER_TILES = ("N39E066", "N39E069", "N42E066")
CANOPY_PCT = 30


def _window(url: str, geometry: dict):
    """Pixels under the polygon, a mask of those inside it, and the window's position. None if they do not meet."""
    with rasterio.open(url) as src:
        shape = transform_geom("EPSG:4326", src.crs, geometry)
        try:
            window = geometry_window(src, [shape])
        except rasterio.errors.WindowError:
            return None
        data, transform = src.read(1, window=window), src.window_transform(window)
        return data, geometry_mask([shape], data.shape, transform, invert=True), transform


def _cover(geometry: dict, year: int) -> dict[str, float]:
    counts = Counter()
    for tile in ESRI_TILES:
        if got := _window(ESRI.format(tile, year), geometry):
            values, n = np.unique(got[0][got[1]], return_counts=True)
            counts.update({int(v): int(c) for v, c in zip(values, n, strict=True)})
    return {name: counts[code] / 100 for code, name in CLASSES.items()}  # 10 m pixels: 100 to a hectare


def _forest(geometry: dict) -> dict[str, float]:
    """Forest is where Hansen's canopy in 2000 and WorldCover 2021 agree, plus what Hansen saw lost in between.

    Hansen alone counts the Aydar-Arnasay reeds in Forish as forest: 7,627 ha, against 1,875 ha in WorldCover.
    """
    out = Counter()
    for tile in HANSEN_TILES:
        if not (got := _window(HANSEN.format("treecover2000", tile), geometry)):
            continue
        canopy, inside, transform = got
        loss = _window(HANSEN.format("lossyear", tile), geometry)[0]
        trees = np.zeros(canopy.shape, "u1")
        for wc in WORLDCOVER_TILES:
            if found := _window(WORLDCOVER.format(wc), geometry):
                part = np.zeros(canopy.shape, "u1")
                reproject((found[0] == 10).astype("u1"), part, src_transform=found[2], src_crs="EPSG:4326",
                          dst_transform=transform, dst_crs="EPSG:4326", resampling=Resampling.mode)
                trees |= part
        latitude = np.radians(transform.f + transform.e * (np.arange(canopy.shape[0]) + 0.5))
        hectares = (111_320 * transform.a) * (110_990 * -transform.e) * np.cos(latitude)[:, None] / 10_000
        hectares = np.broadcast_to(hectares, canopy.shape)
        dense = inside & (canopy > CANOPY_PCT)
        out["hansen_canopy"] += hectares[dense].sum()
        out["mask"] += hectares[dense & ((trees == 1) | (loss > 0))].sum()
        for year in range(1, 26):
            out[f"loss_{2000 + year}"] += hectares[dense & (loss == year)].sum()
    return dict(out)


def _csv(rows: list[dict]) -> bytes:
    text = io.StringIO()
    writer = csv.DictWriter(text, list(rows[0]), lineterminator="\n")
    writer.writeheader()
    writer.writerows({k: round(v, 2) if isinstance(v, float) else v for k, v in row.items()} for row in rows)
    return text.getvalue().encode()


def refresh() -> None:
    districts = dict(sorted(boundaries.polygons().items()))
    with ThreadPoolExecutor(8) as pool:
        cover = [(code, year, pool.submit(_cover, g, year)) for code, g in districts.items() for year in YEARS]
        forest = [(code, pool.submit(_forest, g)) for code, g in districts.items()]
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
