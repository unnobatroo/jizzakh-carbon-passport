"""The pictures under the map: real Sentinel-2 scenes, joined without clouds. Decoration and orientation, never an input to a figure.

`uv run --with pillow python -m etl.satellite_picture` rebuilds both files in web/public/. The search uses Microsoft's Planetary
Computer, the pixels come from the open Sentinel-2 archive on AWS.
"""

import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from urllib.request import Request, urlopen

import numpy as np
import rasterio
from PIL import Image
from rasterio.errors import RasterioIOError
from rasterio.transform import from_bounds
from rasterio.warp import Resampling, reproject, transform_bounds

SEARCH = "https://planetarycomputer.microsoft.com/api/stac/v1/search"
ARCHIVE = "https://sentinel-cogs.s3.us-west-2.amazonaws.com/sentinel-s2-l2a-cogs"
SEASON = "2025-05-01/2025-06-05"  # mountains and fields still green
DAYS = ["2025-05-13", "2025-05-15", "2025-05-16", "2025-05-22", "2025-06-02"]  # chosen by eye: clear, and their colours match
PUBLIC = Path(__file__).parents[1] / "web" / "public"
# name: (west, south, east, north), width in pixels, which of the scenes' smaller copies is fine enough. DistrictMap.tsx places them by the same corners.
PICTURES = {
    "satellite.webp": ((66.15, 39.15, 69.25, 41.35), 2600, 1),
    "surroundings.webp": ((63.4, 37.9, 72.4, 42.6), 1500, 3),
}


def scenes(bbox: tuple[float, ...]) -> list[dict]:
    """Clear scenes of the chosen days in their order, then any other by cloud, to fill what is left."""
    query = {"collections": ["sentinel-2-l2a"], "bbox": bbox, "datetime": SEASON, "query": {"eo:cloud_cover": {"lt": 25}},
             "sortby": [{"field": "eo:cloud_cover", "direction": "asc"}], "limit": 1000}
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


def read(scene: dict, shape: tuple[int, int], transform, overview: int) -> np.ndarray:
    """One scene on the picture's grid, in web Mercator. Black where it has nothing, or is not in the archive."""
    out = np.zeros((3, *shape), "uint8")
    try:
        with rasterio.Env(GDAL_DISABLE_READDIR_ON_OPEN="EMPTY_DIR"), rasterio.open(address(scene), overview_level=overview) as source:
            for band in (1, 2, 3):
                reproject(rasterio.band(source, band), out[band - 1], dst_transform=transform, dst_crs=3857,
                          src_nodata=0, dst_nodata=0, resampling=Resampling.average)
    except RasterioIOError:
        pass
    return out


def picture(bbox: tuple[float, ...], width: int, overview: int) -> np.ndarray:
    bounds = transform_bounds(4326, 3857, *bbox)
    height = round(width * (bounds[3] - bounds[1]) / (bounds[2] - bounds[0]))
    transform = from_bounds(*bounds, width, height)
    out, waiting = np.zeros((3, height, width), "uint8"), scenes(bbox)
    with ThreadPoolExecutor(8) as pool:
        while waiting and (out.max(axis=0) == 0).mean() > 0.00005:
            batch, waiting = waiting[:24], waiting[24:]
            for pixels in pool.map(lambda s: read(s, (height, width), transform, overview), batch):
                empty = (out.max(axis=0) == 0) & (pixels.min(axis=0) > 0)
                out[:, empty] = pixels[:, empty]
    return out.transpose(1, 2, 0)


if __name__ == "__main__":
    for name, size in PICTURES.items():
        Image.fromarray(picture(*size)).save(PUBLIC / name, quality=72, method=6)
        print(name, (PUBLIC / name).stat().st_size // 1000, "kB")
