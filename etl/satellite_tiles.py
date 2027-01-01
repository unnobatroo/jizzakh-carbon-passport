"""The map's background: real Sentinel-2 scenes cut into tiles, sharp inside the region and quiet around it. Never an input to a figure.

`uv run --group satellite python -m etl.satellite_tiles` rebuilds web/public/tiles/. The search uses Microsoft's Planetary Computer,
the pixels come from the open Sentinel-2 archive on AWS.
"""

import json
import math
import shutil
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from PIL import Image, ImageFilter
from rasterio.errors import RasterioIOError
from rasterio.features import rasterize
from rasterio.transform import from_origin
from rasterio.warp import Resampling, reproject, transform_bounds, transform_geom
from rasterio.windows import from_bounds as window_from_bounds
from rasterio.windows import transform as window_transform

from etl import boundaries

SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
ARCHIVE = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs"
SEASON = "2025-05-01/2025-06-05"  # mountains and fields still green
DAYS = [
    "2025-05-13",
    "2025-05-15",
    "2025-05-16",
    "2025-05-22",
    "2025-06-02",
]  # chosen by eye: clear, and their colours match
TILES = Path(__file__).parents[1] / "web" / "public" / "tiles"
BOX = (65.9, 38.85, 69.6, 41.65)  # DistrictMap.tsx keeps the view inside it
SIZE, ZOOMS = 2048, range(5, 11)  # zoom 10 in 2048 px tiles is 15 m a pixel, close to the satellite's own 10 m
EDGE = 20037508.342789244  # half the width of the web Mercator square, in metres


def grid(zoom: int) -> tuple[int, int, int, int]:
    """The first and last tile column and row that touch the box."""
    west, south, east, north = transform_bounds(4326, 3857, *BOX)
    tile = 2 * EDGE / 2**zoom
    return (
        int((west + EDGE) // tile),
        int((EDGE - north) // tile),
        int((east + EDGE) // tile),
        int((EDGE - south) // tile),
    )


def scenes() -> list[dict]:
    """Clear scenes of the chosen days in their order, then any other by cloud, to fill what is left."""
    query = {
        "collections": ["sentinel-2-l2a"],
        "bbox": BOX,
        "datetime": SEASON,
        "query": {"eo:cloud_cover": {"lt": 25}},
        "sortby": [{"field": "eo:cloud_cover", "direction": "asc"}],
        "limit": 1000,
    }
    request = Request(SEARCH, json.dumps(query).encode(), {"Content-Type": "application/json"})
    with urlopen(request) as answer:
        found = [f["properties"] | {"id": f["id"]} for f in json.load(answer)["features"]]

    def order(scene: dict) -> tuple[int, float]:
        day, cloud = scene["datetime"][:10], scene["eo:cloud_cover"]
        return DAYS.index(day) if day in DAYS and cloud < 3 else len(DAYS), cloud

    return sorted(found, key=order)


def address(scene: dict) -> str:
    tile, day = scene["s2:mgrs_tile"], scene["datetime"][:10]
    year, month, _ = day.split("-")
    name = f"{scene['id'][:3]}_{tile}_{day.replace('-', '')}_0_L2A"
    return f"{ARCHIVE}/{int(tile[:2])}/{tile[2]}/{tile[3:]}/{year}/{int(month)}/{name}/TCI.tif"


def read(scene: dict, shape: tuple[int, int], transform) -> tuple[tuple[slice, slice], np.ndarray] | None:
    """One scene and its place in the picture. None when the archive lacks it."""
    try:
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(address(scene)) as source:
            window = (
                window_from_bounds(*transform_bounds(source.crs, 3857, *source.bounds), transform)
                .round_offsets()
                .round_lengths()
            )
            rows = slice(max(0, window.row_off), min(shape[0], window.row_off + window.height))
            columns = slice(max(0, window.col_off), min(shape[1], window.col_off + window.width))
            if rows.start >= rows.stop or columns.start >= columns.stop:
                return None
            window = rasterio.windows.Window.from_slices(rows, columns)
            out = np.zeros((3, window.height, window.width), "uint8")
            for band in (1, 2, 3):
                reproject(
                    rasterio.band(source, band),
                    out[band - 1],
                    dst_transform=window_transform(window, transform),
                    dst_crs=3857,
                    src_nodata=0,
                    dst_nodata=0,
                    resampling=Resampling.average,
                )
            return (rows, columns), out
    except RasterioIOError:
        return None


def mosaic(shape: tuple[int, int], transform) -> np.ndarray:
    """The clearest scene wins each pixel. A later one is tinted to match where they overlap, so no seam shows."""
    out, waiting = np.zeros((3, *shape), "uint8"), scenes()
    with ThreadPoolExecutor(4) as pool:
        while waiting and (out[:, ::16, ::16].max(axis=0) == 0).mean() > 0.0001:
            batch, waiting = waiting[:8], waiting[8:]
            for found in pool.map(lambda s: read(s, shape, transform), batch):
                if found is None:
                    continue
                place, pixels = found
                there = out[(slice(None), *place)]
                has, had = pixels.min(axis=0) > 0, there.max(axis=0) > 0
                both, empty = has & had, has & ~had
                if not empty.any():
                    continue
                if both.sum() > 10_000:
                    gain = np.median(there[:, both], axis=1) / np.median(pixels[:, both], axis=1)
                    pixels = np.clip(pixels * np.clip(gain, 0.7, 1.4)[:, None, None].astype("float32"), 1, 255).astype(
                        "uint8"
                    )
                there[:, empty] = pixels[:, empty]
    return out


def quieten_surroundings(picture: Image.Image, transform) -> Image.Image:
    """Everything outside the region goes soft and dark, so the eye stays on the region."""
    outlines = [transform_geom(4326, 3857, shape) for shape in boundaries.polygons().values()]
    inside = Image.fromarray(
        rasterize([(o, 255) for o in outlines], (picture.height, picture.width), transform=transform, dtype="uint8")
    )
    small = picture.resize((picture.width // 16, picture.height // 16), Image.Resampling.BOX).filter(
        ImageFilter.GaussianBlur(3)
    )
    grey = small.convert("L").convert("RGB")
    around = Image.blend(Image.blend(small, grey, 0.35), Image.new("RGB", small.size, "#21201c"), 0.5).resize(
        picture.size, Image.Resampling.BICUBIC
    )
    return Image.composite(picture, around, inside)


def canvas(size: int) -> tuple[tuple[int, int], rasterio.Affine]:
    """The shape and place of a picture that fills the tiles of the closest zoom."""
    left, first, right, last = grid(max(ZOOMS))
    metres = 2 * EDGE / 2 ** max(ZOOMS) / size
    return ((last - first + 1) * size, (right - left + 1) * size), from_origin(
        left * size * metres - EDGE, EDGE - first * size * metres, metres, metres
    )


def cut(picture: Image.Image, size: int, folder: Path, shrink_with=Image.Resampling.LANCZOS, **options) -> None:
    """Writes the picture as tiles for every zoom."""
    left, first, _, _ = grid(max(ZOOMS))
    shutil.rmtree(folder, ignore_errors=True)
    for zoom in reversed(ZOOMS):
        shrink = 2 ** (max(ZOOMS) - zoom)
        scaled = picture.resize((math.ceil(picture.width / shrink), math.ceil(picture.height / shrink)), shrink_with)
        west, north, east, south = grid(zoom)
        for x in range(west, east + 1):
            for y in range(north, south + 1):
                corner = (x * size - left * size // shrink, y * size - first * size // shrink)
                file = folder / str(zoom) / str(x) / f"{y}.webp"
                file.parent.mkdir(parents=True, exist_ok=True)
                scaled.crop((*corner, corner[0] + size, corner[1] + size)).save(file, method=5, **options)
    files = list(folder.rglob("*.webp"))
    print(folder.name, len(files), "tiles,", round(sum(f.stat().st_size for f in files) / 1e6, 1), "MB")


if __name__ == "__main__":
    Image.MAX_IMAGE_PIXELS = None
    shape, transform = canvas(SIZE)
    cut(
        quieten_surroundings(Image.fromarray(mosaic(shape, transform).transpose(1, 2, 0)), transform),
        SIZE,
        TILES,
        quality=74,
    )
