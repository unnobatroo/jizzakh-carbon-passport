"""The maps the calculation reads, drawn over the satellite picture: land cover, and the forest with what it lost.

`uv run --group satellite python -m etl.ground_tiles` rebuilds web/public/ground/. The sources and the rule for what counts as
forest are those of etl/pixels.py. The colours are shared with the page through web/src/ground.json.
"""

import json

import numpy as np
import rasterio
from PIL import Image
from rasterio.features import rasterize
from rasterio.transform import array_bounds
from rasterio.warp import Resampling, reproject, transform_bounds, transform_geom
from rasterio.windows import Window, intersect

from etl import boundaries
from etl.land_cover import (
    CANOPY_PCT,
    CLASSES,
    ESRI,
    ESRI_TILES,
    HANSEN,
    HANSEN_TILES,
    WORLDCOVER,
    WORLDCOVER_TILES,
    YEARS,
)
from etl.satellite_tiles import TILES, canvas, cut

SIZE = 1024  # zoom 10 in 1024 px tiles is about 30 m a pixel, the grain of the forest map
FOLDER = TILES.parent / "ground"
COLOURS = json.loads((TILES.parents[1] / "src" / "ground.json").read_text())


def read(urls: list[str], shape, transform, resampling=Resampling.nearest, only: int | None = None) -> np.ndarray:
    """One picture out of neighbouring map sheets. With `only`, 1 where that class is and 2 elsewhere, settled before the picture is scaled."""
    out = np.zeros(shape, "uint8")
    with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"):
        for url in urls:
            with rasterio.open(url) as sheet:
                source, given = rasterio.band(sheet, 1), {}
                if only:
                    whole = Window(0, 0, sheet.width, sheet.height)
                    window = sheet.window(*transform_bounds(3857, sheet.crs, *array_bounds(*shape, transform)))
                    if not intersect(window, whole):
                        continue
                    window = window.intersection(whole)
                    source, given = (
                        np.where(sheet.read(1, window=window) == only, 1, 2).astype("u1"),
                        {"src_transform": sheet.window_transform(window), "src_crs": sheet.crs},
                    )
                reproject(
                    source,
                    out,
                    **given,
                    dst_transform=transform,
                    dst_crs=3857,
                    src_nodata=0,
                    dst_nodata=0,
                    resampling=resampling,
                    init_dest_nodata=False,
                    num_threads=4,
                )
    return out


def paint(masks: dict[str, np.ndarray], colours: dict[str, str], inside: np.ndarray) -> Image.Image:
    """Later masks lie on top. Outside the region and between the masks the satellite picture shows."""
    out = np.zeros((*inside.shape, 4), "uint8")
    for name, mask in masks.items():
        out[mask & inside] = [*bytes.fromhex(colours[name][1:]), 255]
    return Image.fromarray(out)


if __name__ == "__main__":
    shape, transform = canvas(SIZE)
    outlines = [(transform_geom(4326, 3857, g), 1) for g in boundaries.polygons().values()]
    inside = rasterize(outlines, shape, transform=transform, dtype="uint8") == 1

    cover = read([ESRI.format(t, max(YEARS)) for t in ESRI_TILES], shape, transform, Resampling.mode)
    land = paint({name: cover == code for code, name in CLASSES.items()}, COLOURS["land"], inside)
    cut(land, SIZE, FOLDER / "land", Image.Resampling.NEAREST, lossless=True)

    canopy, loss = (
        read([HANSEN.format(layer, t) for t in HANSEN_TILES], shape, transform)
        for layer in ("treecover2000", "lossyear")
    )
    trees = read([WORLDCOVER.format(t) for t in WORLDCOVER_TILES], shape, transform, Resampling.mode, only=10) == 1
    dense = canopy > CANOPY_PCT
    forest = paint({"standing": dense & trees & (loss == 0), "lost": dense & (loss > 0)}, COLOURS["forest"], inside)
    cut(forest, SIZE, FOLDER / "forest", Image.Resampling.NEAREST, lossless=True)
