"""Reads the land cover and forest maps pixel by pixel. Only `land_cover.refresh` needs it: `uv run --group satellite python -m etl.run --refresh`."""

import os
from collections import Counter

import numpy as np
import rasterio
from rasterio.enums import Resampling
from rasterio.features import geometry_mask, geometry_window
from rasterio.warp import reproject, transform_geom

from etl.land_cover import CANOPY_PCT, CLASSES, ESRI, ESRI_TILES, HANSEN, HANSEN_TILES, WORLDCOVER, WORLDCOVER_TILES

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")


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


def cover(geometry: dict, year: int) -> dict[str, float]:
    counts = Counter()
    for tile in ESRI_TILES:
        if got := _window(ESRI.format(tile, year), geometry):
            values, n = np.unique(got[0][got[1]], return_counts=True)
            counts.update({int(v): int(c) for v, c in zip(values, n, strict=True)})
    return {name: counts[code] / 100 for code, name in CLASSES.items()}  # 10 m pixels: 100 to a hectare


def forest(geometry: dict) -> dict[str, float]:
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
                reproject(
                    (found[0] == 10).astype("u1"),
                    part,
                    src_transform=found[2],
                    src_crs="EPSG:4326",
                    dst_transform=transform,
                    dst_crs="EPSG:4326",
                    resampling=Resampling.mode,
                )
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
