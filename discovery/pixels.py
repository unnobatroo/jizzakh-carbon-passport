"""The parts of the discovery check that read maps pixel by pixel: land cover and ODIAC."""

from __future__ import annotations

import os
import urllib.request
import zlib
from concurrent.futures import ThreadPoolExecutor

import geopandas as gpd
import numpy as np
import rasterio
from downloads import C_TO_CO2, CACHE, EQUAL_AREA, HANSEN, IO_LULC, ODIAC, PAIR, PLANTS, WORLDCOVER, trap
from rasterio.features import geometry_mask, geometry_window

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")

IO_CLASS = {
    0: "nodata",
    1: "water",
    2: "trees",
    4: "flooded_veg",
    5: "crops",
    7: "built",
    8: "bare",
    9: "snow",
    10: "cloud",
    11: "rangeland",
}
WC_CLASS = {
    10: "trees",
    20: "shrub",
    30: "grass",
    40: "crops",
    50: "built",
    60: "bare",
    70: "snow",
    80: "water",
    90: "wetland",
    95: "mangrove",
    100: "moss",
}


# --------------------------------------------------------------- land cover


def read_masked(url: str, shape: gpd.GeoSeries) -> np.ndarray | None:
    """Pixels inside the polygon; 255 outside it. None if the tile misses the polygon."""
    with rasterio.open(url) as src:
        geom = shape.to_crs(src.crs).iloc[0]
        try:
            win = geometry_window(src, [geom])
        except rasterio.errors.WindowError:
            return None
        data = src.read(1, window=win)
        inside = geometry_mask([geom], data.shape, src.window_transform(win), invert=True)
        return np.where(inside, data, 255).astype("u1")


def tree_change(stack: list[np.ndarray], years: list[int]) -> dict:
    """Yearly tree loss and gain in ha at 10 m, raw and with a two-year persistence filter."""
    t = [a == 2 for a in stack]
    valid = np.logical_and.reduce([(a != 0) & (a != 10) & (a != 255) for a in stack])
    ha = lambda m: float((m & valid).sum()) / 100
    out = {}
    for i in range(len(years) - 1):
        row = {"loss": ha(t[i] & ~t[i + 1]), "gain": ha(~t[i] & t[i + 1])}
        if 1 <= i < len(years) - 2:
            row["persistent_loss"] = ha(t[i - 1] & t[i] & ~t[i + 1] & ~t[i + 2])
            row["persistent_gain"] = ha(~t[i - 1] & ~t[i] & t[i + 1] & t[i + 2])
        out[f"{years[i]}-{years[i + 1]}"] = row
    return out


def check_land_cover(hdx) -> dict:
    print("\n4. Land cover")
    years, tiles = list(range(2017, 2026)), ("42S", "42T")
    jobs = {}
    with ThreadPoolExecutor(8) as ex:
        for code in PAIR:
            shape = hdx.loc[[code]].geometry
            for y in years:
                for t in tiles:
                    jobs["io", code, y, t] = ex.submit(read_masked, f"{IO_LULC}/{t}_{y}.tif", shape)
            for v, y in (("v100", 2020), ("v200", 2021)):
                jobs["wc", code, y] = ex.submit(
                    read_masked, f"{WORLDCOVER}/{v}/{y}/map/ESA_WorldCover_10m_{y}_{v}_N39E066_Map.tif", shape
                )
            for layer in ("treecover2000", "lossyear"):
                for t in ("40N_060E", "50N_060E"):
                    jobs[layer, code, t] = ex.submit(
                        read_masked, f"{HANSEN}/Hansen_GFC-2025-v1.13_{layer}_{t}.tif", shape
                    )
    got = {k: f.result() for k, f in jobs.items()}

    out = {}
    for code, name in PAIR.items():
        district_ha = hdx.loc[[code]].to_crs(EQUAL_AREA).area.iloc[0] / 1e4
        io_ha: dict[int, dict[str, float]] = {}
        for y in years:
            counts: dict[str, float] = {}
            for t in tiles:
                a = got["io", code, y, t]
                if a is not None:
                    for v, n in zip(*np.unique(a[(a != 255) & (a != 0)], return_counts=True)):
                        counts[IO_CLASS[int(v)]] = counts.get(IO_CLASS[int(v)], 0) + int(n) / 100
            io_ha[y] = counts
        change: dict[str, dict[str, float]] = {}
        for t in tiles:
            stack = [got["io", code, y, t] for y in years]
            if stack[0] is not None:
                for period, row in tree_change(stack, years).items():
                    acc = change.setdefault(period, {})
                    for k, v in row.items():
                        acc[k] = acc.get(k, 0) + v
        wc = {}
        for y in (2020, 2021):
            a = got["wc", code, y]
            n_in = (a != 255).sum()
            wc[y] = {
                WC_CLASS[int(v)]: round(int(n) / n_in * district_ha)
                for v, n in zip(*np.unique(a[(a != 255) & (a != 0)], return_counts=True))
            }
        cover = [got["treecover2000", code, t] for t in ("40N_060E", "50N_060E")]
        loss = [got["lossyear", code, t] for t in ("40N_060E", "50N_060E")]
        px = district_ha / sum((c != 255).sum() for c in cover if c is not None)
        hansen = {
            "canopy_over_30pct_2000_ha": round(sum(((c != 255) & (c > 30)).sum() for c in cover if c is not None) * px),
            "loss_2001_2025_ha": round(sum(((c != 255) & (c > 0)).sum() for c in loss if c is not None) * px, 1),
        }
        out[name] = {
            "io_lulc_ha": {y: {k: round(v) for k, v in c.items()} for y, c in io_ha.items()},
            "io_tree_change_ha": {p: {k: round(v) for k, v in r.items()} for p, r in change.items()},
            "worldcover_ha": wc,
            "hansen": hansen,
        }
        trees = [round(io_ha[y].get("trees", 0)) for y in years]
        print(
            f"  {name}: IO trees 2017-2025 {trees} ha; WorldCover trees {wc[2020].get('trees', 0):,} then {wc[2021].get('trees', 0):,} ha; "
            f"Hansen canopy >30% {hansen['canopy_over_30pct_2000_ha']:,} ha, 25-year loss {hansen['loss_2001_2025_ha']} ha"
        )
        for p, r in change.items():
            print(f"    {p}: " + ", ".join(f"{k} {v:,.0f}" for k, v in r.items()))

    z = out["Zomin"]
    worst = max(z["io_tree_change_ha"].items(), key=lambda kv: kv[1]["loss"])
    fake = worst[1]["loss"] * 63 * C_TO_CO2
    trap(
        f"Zomin tree 'loss' of {worst[1]['loss']:,} ha in {worst[0]} is classifier flicker; Hansen finds {z['hansen']['loss_2001_2025_ha']} ha in 25 years. "
        f"Booked at IPCC's 63 tC/ha woody-crop stock it would invent {fake:,.0f} tCO2"
    )
    trap(
        f"WorldCover trees in Zomin go from {z['worldcover_ha'][2020]['trees']:,} to {z['worldcover_ha'][2021]['trees']:,} ha between versions: never difference them"
    )
    return out


# -------------------------------------------------------------------- ODIAC


def check_odiac(hdx) -> dict:
    """January and July 2022. Files are sorted north to south, so reading stops after Jizzakh."""
    from exactextract import exact_extract

    print("\n6. ODIAC")
    width, r0, r1, c0, c1 = 43200, int((90 - 41.4) * 120), int((90 - 39.2) * 120), int(245.5 * 120), int(249.5 * 120)
    start, stop = 8 + width * 4 * r0, 8 + width * 4 * r1

    def month(ym: str) -> np.ndarray:
        path = CACHE / f"odiac_{ym}.npy"
        if path.exists():
            return np.load(path)
        z, parts, pos = zlib.decompressobj(31), [], 0
        with urllib.request.urlopen(f"{ODIAC}/20{ym[:2]}/odiac2025_1km_excl_intl_{ym}.tif.gz", timeout=60) as r:
            while pos < stop and (chunk := r.read(1 << 20)):
                x = z.decompress(chunk)
                if pos + len(x) > start:
                    parts.append(x[max(0, start - pos) :])
                pos += len(x)
        a = np.frombuffer(b"".join(parts)[: stop - start], "<f4").reshape(-1, width)[:, c0:c1].copy()
        np.save(path, a)
        return a

    out = {}
    with ThreadPoolExecutor(2) as ex:
        grids = dict(zip(("2201", "2207"), ex.map(month, ("2201", "2207"))))
    for ym, a in grids.items():
        tif = CACHE / f"odiac_{ym}.tif"
        with rasterio.open(
            tif,
            "w",
            driver="GTiff",
            height=a.shape[0],
            width=a.shape[1],
            count=1,
            dtype="float32",
            crs=4326,
            transform=rasterio.transform.from_origin(65.5, 90 - r0 / 120, 1 / 120, 1 / 120),
        ) as dst:
            dst.write(a, 1)
        r = exact_extract(
            str(tif), hdx.reset_index(), ["sum", "max"], include_cols=["soato"], output="pandas"
        ).set_index("soato")
        t = r["sum"] * C_TO_CO2
        out[ym] = {c: round(v) for c, v in t.items()}
        print(
            f"  20{ym[:2]}-{ym[2:]}: region {t.sum():,.0f} tCO2, Zomin {t['1708218']:,.0f}, Zafarobod {t['1708225']:,.0f}"
        )
        if ym == "2201":
            p = PLANTS["Huaxin"]
            i, j = int((90 - p["lat"]) * 120) - r0, int((p["lon"] - 65.5) * 120)
            near = float(a[i - 2 : i + 3, j - 2 : j + 3].max()) * C_TO_CO2
            one = float(r["max"]["1708218"]) * C_TO_CO2
            trap(
                f"one ODIAC cell in Zomin holds {one:,.0f} tCO2/month, {100 * one / t.sum():.0f}% of the region, while the cells around Huaxin peak at {near:.0f}: "
                "do not use ODIAC to place industrial emissions here"
            )
    return out
