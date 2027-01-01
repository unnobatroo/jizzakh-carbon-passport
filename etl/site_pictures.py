"""The Forish cement plant from above, one picture a date, for the findings card. Never an input to a figure.

`uv run --group satellite python -m etl.site_pictures` rebuilds web/public/forish/ from the open Sentinel-2 archive on AWS.
"""

import numpy as np
import rasterio
from PIL import Image, ImageFilter
from rasterio.enums import Resampling
from rasterio.warp import transform
from rasterio.windows import Window

from etl.satellite_tiles import ARCHIVE, TILES

LON, LAT = 67.4390, 40.3843
METRES, PIXELS = 1400, 840  # 10 m pixels, enlarged smoothly
# Clear scenes over one MGRS tile and one orbit, so the light and the angle match
SCENES = [
    "S2A_42TUK_20191012",
    "S2A_42TUK_20210822",
    "S2B_42TUK_20220723",
    "S2A_42TUK_20230802",
    "S2B_42TUK_20240831",
    "S2B_42TUK_20250627",
    "S2C_42TUK_20260915",
]
FOLDER = TILES.parent / "forish"


def picture(scene: str) -> Image.Image:
    """Red, green and blue light, stretched alike on every date. The archive's ready picture burns out bright ground."""
    day, half = scene[-8:], METRES // 20
    light = []
    for band in ("B04", "B03", "B02"):
        with rasterio.open(f"{ARCHIVE}/42/T/UK/{day[:4]}/{int(day[4:6])}/{scene}_0_L2A/{band}.tif") as source:
            (x,), (y,) = transform(4326, source.crs, [LON], [LAT])
            row, column = source.index(x, y)
            window = Window(column - half, row - half, 2 * half, 2 * half)
            light.append(source.read(1, window=window, out_shape=(PIXELS, PIXELS), resampling=Resampling.cubic_spline))
    print(scene, [int(np.median(b)) for b in light])
    colours = np.clip((np.dstack(light) - 300.0) / 5200, 0, 1) ** 0.65
    return Image.fromarray((colours * 255).astype("uint8")).filter(ImageFilter.UnsharpMask(8, 120, 0))


if __name__ == "__main__":
    FOLDER.mkdir(parents=True, exist_ok=True)
    for scene in SCENES:
        day = scene[-8:]
        picture(scene).save(FOLDER / f"{day[:4]}-{day[4:6]}-{day[6:]}.webp", quality=80, method=6)
