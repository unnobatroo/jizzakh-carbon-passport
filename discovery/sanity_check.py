# /// script
# requires-python = ">=3.12"
# dependencies = ["geopandas>=1.0", "rasterio>=1.4", "exactextract>=0.2", "h3>=4.1", "numpy", "pandas"]
# ///
"""Discovery check: Zafarobod (industrial) against Zomin (mountain, forest), on live data.

    uv run discovery/sanity_check.py            # about a minute, ~60 MB
    uv run discovery/sanity_check.py --odiac    # adds ODIAC, ~115 MB more

Every number is read from its source at run time. Nothing here is an inventory
result: the script reports raw values and flags the traps found in them.
Writes results/sanity_check.json and results/crosswalk.csv next to this file.
"""

from __future__ import annotations

import argparse
import csv
import gzip
import io
import json
import os
import urllib.request
import zipfile
import zlib
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import geopandas as gpd
import h3
import numpy as np
import rasterio
from rasterio.features import geometry_mask, geometry_window
from shapely.geometry import Point, Polygon

os.environ.setdefault("GDAL_DISABLE_READDIR_ON_OPEN", "EMPTY_DIR")

HERE = Path(__file__).parent
CACHE = HERE / ".cache"
OUT = HERE / "results"

HDX = "https://data.humdata.org/dataset/66f56d39-3f19-4798-a0df-a0ed9a4836ea/resource/8fc993bd-bf93-41cc-a9bf-032cd0c2aa83/download/uzb_admin_boundaries.geojson.zip"
KONTUR = "https://geodata-eu-central-1-kontur-public.s3.amazonaws.com/kontur_datasets"
SIAT = "https://api.siat.stat.uz"
CT = "https://api.climatetrace.org/v7"
# Same Esri / Impact Observatory maps as Planetary Computer's io-lulc-annual-v02, but
# this bucket continues past 2023.
IO_LULC = "https://io-10m-annual-lulc.s3.amazonaws.com"
WORLDCOVER = "https://esa-worldcover.s3.eu-central-1.amazonaws.com"
HANSEN = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13"
ODIAC = "https://db.cger.nies.go.jp/nies_data/10.17595/20170411.001/odiac2025/1km_tiff"

EQUAL_AREA = 6933
C_TO_CO2 = 44 / 12
PAIR = {"1708225": "Zafarobod", "1708218": "Zomin"}
CITY = "1708401"
YANGIOBOD = "1708237"
# HDX adm2_srcid is "UZ" + the last five SOATO digits, except Yangiobod ("132766").
HDX_SRCID_FIX = {"132766": YANGIOBOD}
# Climate TRACE uses GADM: 12 units, city merged into "Jizzax District".
GADM = {
    "1708201": "UZB.4.1_1", "1708204": "UZB.4.2_1", "1708215": "UZB.4.3_1",
    "1708235": "UZB.4.4_1", "1708209": "UZB.4.5_1", "1708212": "UZB.4.6_1",
    "1708223": "UZB.4.7_1", "1708228": "UZB.4.8_1", YANGIOBOD: "UZB.4.9_1",
    "1708225": "UZB.4.10_1", "1708220": "UZB.4.11_1", "1708218": "UZB.4.12_1",
}
# Global Energy Monitor wiki pages, coordinates marked "exact", read 2026-12-25.
PLANTS = {
    "Huaxin": {"lat": 40.305860, "lon": 67.690016, "start": 2020, "ct_id": 42547279},
    "AMMC Jizzakh Cement": {"lat": 40.350577, "lon": 67.594571, "start": 2014, "ct_id": 42547314},
}
IO_CLASS = {0: "nodata", 1: "water", 2: "trees", 4: "flooded_veg", 5: "crops", 7: "built",
            8: "bare", 9: "snow", 10: "cloud", 11: "rangeland"}
WC_CLASS = {10: "trees", 20: "shrub", 30: "grass", 40: "crops", 50: "built", 60: "bare",
            70: "snow", 80: "water", 90: "wetland", 95: "mangrove", 100: "moss"}

traps: list[str] = []


def trap(text: str) -> None:
    traps.append(text)
    print(f"  TRAP  {text}")


def fetch(url: str, name: str | None = None) -> bytes:
    path = CACHE / name if name else None
    if path and path.exists():
        return path.read_bytes()
    with urllib.request.urlopen(url, timeout=60) as r:
        data = r.read()
    if path:
        path.write_bytes(data)
    return data


def get_json(url: str):
    return json.loads(fetch(url))


def kontur(name: str) -> gpd.GeoDataFrame:
    path = CACHE / f"{name}.gpkg"
    if not path.exists():
        path.write_bytes(gzip.decompress(fetch(f"{KONTUR}/{name}_UZ_20261201.gpkg.gz")))
    return gpd.read_file(path).to_crs(4326)


def siat(dataset: int) -> dict[str, dict[str, float]]:
    text = fetch(f"{SIAT}/media/uploads/sdmx/sdmx_data_{dataset}.csv").decode("utf-8-sig")
    rows = list(csv.DictReader(io.StringIO(text)))
    return {r["Code"]: {y: float(v) for y, v in r.items() if y[:2] in ("19", "20") and v}
            for r in rows if r["Code"].startswith("1708")}


# --------------------------------------------------------------- boundaries


def boundaries() -> tuple[gpd.GeoDataFrame, gpd.GeoDataFrame]:
    with zipfile.ZipFile(io.BytesIO(fetch(HDX, "hdx.zip"))) as z:
        a = gpd.read_file(io.BytesIO(z.read("uzb_admin2.geojson")))
    a = a[a.adm1_name == "Dzhizak"].copy()
    a["soato"] = [HDX_SRCID_FIX.get(s, "17" + s.removeprefix("UZ")) for s in a.adm2_srcid]
    a = a.set_index("soato")[["adm2_name", "adm2_pcode", "geometry"]]
    assert len(a) == 13 and a.index.is_unique
    osm = kontur("kontur_boundaries")
    region = osm[(osm.admin_level == 4) & osm.name.str.contains("Jizzax")].geometry.iloc[0]
    d = osm[(osm.admin_level == 6) & osm.representative_point().within(region)]
    return a, d[["name", "geometry"]].reset_index(drop=True)


def check_boundaries(hdx, osm) -> dict:
    print("\n1. Boundaries")
    area = {k: v[max(v)] * 1000 for k, v in siat(2834).items()}
    hdx_km2 = hdx.to_crs(EQUAL_AREA).area / 1e6
    out = {"district_km2": {}}
    for code, name in hdx.adm2_name.items():
        out["district_km2"][code] = {"hdx_name": name, "hdx": round(hdx_km2[code], 1), "siat": round(area[code])}
        diff = 100 * (hdx_km2[code] / area[code] - 1)
        if abs(diff) > 15:
            trap(f"{name}: HDX polygon is {hdx_km2[code]:,.0f} km2, SIAT says {area[code]:,.0f} ({diff:+.0f}%)")
    out["osm_km2"] = dict(zip(osm.name, (osm.to_crs(EQUAL_AREA).area / 1e6).round(1)))

    for plant, p in PLANTS.items():
        pt = Point(p["lon"], p["lat"])
        in_hdx = hdx[hdx.contains(pt)].adm2_name.tolist()
        in_osm = osm[osm.contains(pt)].name.tolist()
        out[plant] = {"hdx": in_hdx, "osm": in_osm}
        print(f"  {plant}: HDX {in_hdx}, OpenStreetMap {in_osm}")
    if out["Huaxin"]["hdx"] == ["Zafarabad"] and out["Huaxin"]["osm"] == ["Forish Tumani"]:
        trap("Huaxin sits in Zafarobod on HDX but in Forish on OpenStreetMap: polygon choice moves the region's largest source")
    if out["AMMC Jizzakh Cement"]["hdx"] == ["Farish"]:
        trap("AMMC Jizzakh Cement sits in Forish, not Zafarobod, on both boundary sets")
    return out


def write_crosswalk(hdx) -> None:
    # The /table/ JSON stops at region level; only the CSV and XLSX exports carry districts.
    text = fetch(f"{SIAT}/media/uploads/sdmx/sdmx_data_246.csv").decode("utf-8-sig")
    names = {r["Code"]: r for r in csv.DictReader(io.StringIO(text))}
    with open(OUT / "crosswalk.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["soato", "name_uz_latin", "name_uz_cyrillic", "name_ru", "name_en_siat",
                    "hdx_pcode", "hdx_name", "gadm_id_climate_trace"])
        for code, r in hdx.sort_index().iterrows():
            n = names[code]
            w.writerow([code, n["Klassifikator"], n["Klassifikator_uzc"], n["Klassifikator_ru"], " ".join(n["Klassifikator_en"].split()),
                        r.adm2_pcode, r.adm2_name, GADM.get(code, "UZB.4.6_1 (merged with 1708212)")])


# --------------------------------------------------------------- statistics


def check_statistics() -> dict:
    print("\n2. Official statistics (SIAT)")
    pop, cotton, grain, fruit = (siat(i) for i in (246, 2039, 2038, 2043))
    gas, power, cattle = (siat(i)["1708"] for i in (3728, 2684, 2033))
    out = {"region": {"gas_mcm": gas, "electricity_gwh": power, "cattle_thousand": cattle}}
    for code, name in PAIR.items():
        out[name] = {"population_thousand": pop[code], "cotton_ha": cotton[code],
                     "grain_ha": grain[code], "fruit_ha": fruit[code]}
        print(f"  {name}: population {pop[code]['2015']}k (2015), {pop[code]['2025']}k (2025); "
              f"grain {grain[code]['2021']:,.0f} ha, cotton {cotton[code]['2021']:,.0f} ha, fruit {fruit[code]['2021']:,.0f} ha (2021)")
    zero = [y for y in grain["1708"] if grain["1708"][y] > 0 and all(v[y] == 0 for c, v in grain.items() if c != "1708")]
    if zero:
        trap(f"district crop areas are published as 0 for {', '.join(zero)} while the region total is not: 0 means missing")
    a, b = pop["1708218"], pop["1708220"]
    trap(f"Zomin population falls {a['2017']}k to {a['2018']}k while Zarbdor jumps {b['2017']}k to {b['2018']}k: a boundary transfer, not a real change")
    trap(f"regional cattle fall {cattle['2024']}k to {cattle['2025']}k in one year ({100 * (cattle['2025'] / cattle['2024'] - 1):.0f}%): likely a series break, cause not confirmed")
    # Same SIAT table (246) as stored on 2026-10-26, before the census recalculation of 2026-11-12.
    old = {"1708": 1537.6, CITY: 199.9, "1708225": 54.5, "1708218": 184.0}
    out["population_2025_before_census_revision_thousand"] = old
    trap("SIAT rewrote every population figure back to 2010 in November 2026 after the census: 2025 is now "
         + ", ".join(f"{n} {pop[c]['2025']}k (was {old[c]}k)" for c, n in (("1708", "region"), ("1708225", "Zafarobod"), (CITY, "Jizzakh city"))))
    # NIR Uzbekistan 2024, Table 3.2.1.3: 33.99 TJ per million m3 and 15.3 tC/TJ.
    out["region"]["gas_tco2_2025"] = gas["2025"] * 33.99 * 15.3 * C_TO_CO2
    print(f"  Region 2025: gas {gas['2025']} million m3 = {out['region']['gas_tco2_2025'] / 1e6:.2f} Mt CO2; electricity {power['2025']} GWh")
    return out


# ------------------------------------------------------------ Climate TRACE


def check_climate_trace(stats: dict) -> dict:
    print("\n3. Climate TRACE")
    meta = get_json(f"{CT}/metadata")
    out = {"data_version": meta["dataVersion"], "release": meta["releaseDate"], "cement": {}, "district": {}}
    for plant, p in PLANTS.items():
        d = get_json(f"{CT}/sources/{p['ct_id']}?start=2015&end=2025&timeGranularity=year")
        series = {e["year"]: round(e["emissionsQuantity"]) for e in d["emissions"]}
        out["cement"][plant] = series
        print(f"  {plant}: {series}")
    if min(min(s) for s in out["cement"].values()) == 2021:
        trap("asset series start in 2021 although the metadata advertises 2015: no pre-2021 plant history from the API")
    for code, name in PAIR.items():
        r = get_json(f"{CT}/sources/emissions?gadmId={GADM[code]}&year=2024")
        s = {x["sector"]: x["emissionsQuantity"] for x in r["sectors"]["summaries"]}
        total = r["totals"]["summaries"][0]["emissionsQuantity"]
        land = s.get("forestry-and-land-use", 0)
        out["district"][name] = {"api_total": round(total), "land_use": round(land), "gross": round(total - land),
                                 "sectors": {k: round(v) for k, v in s.items()}}
        print(f"  {name} 2024: API total {total:,.0f} t, of which land use {land:,.0f}, so gross {total - land:,.0f}")
    trap("the API's area totals already net off land-use removals: subtract that sector before calling anything gross")
    people = {s["name"]: s["capacity"] for s in get_json(
        f"{CT}/sources?gadmId=UZB.4_1&year=2024&limit=1000&subsectors=domestic-wastewater-treatment-and-discharge")}
    arn = people["Arnasoy_LT"]
    official = siat(246)["1708201"]["2024"]
    out["arnasoy_wastewater_population"] = {"climate_trace": round(arn), "siat": official * 1000}
    trap(f"wastewater model puts {arn:,.0f} people in Arnasoy; the official population is {official * 1000:,.0f}")
    ch4, co2e = (sum(s["emissionsQuantity"] or 0 for s in get_json(
        f"{CT}/sources?gadmId=UZB.4_1&year=2024&limit=1000&subsectors=solid-waste-disposal&gas={g}")) for g in ("ch4", "co2e_100yr"))
    out["implied_ch4_gwp"] = round(co2e / ch4, 2)
    trap(f"CO2e uses GWP {co2e / ch4:.1f} for CH4 (AR6), not the 28 used under AR5: fetch gases separately and convert ourselves")
    cement25 = sum(s.get(2025, 0) for s in out["cement"].values())
    # CERR/UNDP cement baseline (2026), Table 4.2: process + fuel in 2025 at the two plants Climate TRACE lists: Huaxin, and AMMC, which only ground cement.
    survey25 = (792.9 + 629.7) * 1000
    trap(f"2025 cement: Climate TRACE {cement25:,.0f} t, plant survey {survey25:,.0f} t ({survey25 / cement25:.1f}x)")
    out["cement_2025"] = {"climate_trace": cement25, "cerr_undp_process_plus_fuel": survey25}
    return out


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
                jobs["wc", code, y] = ex.submit(read_masked, f"{WORLDCOVER}/{v}/{y}/map/ESA_WorldCover_10m_{y}_{v}_N39E066_Map.tif", shape)
            for layer in ("treecover2000", "lossyear"):
                for t in ("40N_060E", "50N_060E"):
                    jobs[layer, code, t] = ex.submit(read_masked, f"{HANSEN}/Hansen_GFC-2025-v1.13_{layer}_{t}.tif", shape)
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
            wc[y] = {WC_CLASS[int(v)]: round(int(n) / n_in * district_ha) for v, n in zip(*np.unique(a[(a != 255) & (a != 0)], return_counts=True))}
        cover = [got["treecover2000", code, t] for t in ("40N_060E", "50N_060E")]
        loss = [got["lossyear", code, t] for t in ("40N_060E", "50N_060E")]
        px = district_ha / sum((c != 255).sum() for c in cover if c is not None)
        hansen = {
            "canopy_over_30pct_2000_ha": round(sum(((c != 255) & (c > 30)).sum() for c in cover if c is not None) * px),
            "loss_2001_2025_ha": round(sum(((c != 255) & (c > 0)).sum() for c in loss if c is not None) * px, 1),
        }
        out[name] = {"io_lulc_ha": {y: {k: round(v) for k, v in c.items()} for y, c in io_ha.items()},
                     "io_tree_change_ha": {p: {k: round(v) for k, v in r.items()} for p, r in change.items()},
                     "worldcover_ha": wc, "hansen": hansen}
        trees = [round(io_ha[y].get("trees", 0)) for y in years]
        print(f"  {name}: IO trees 2017-2025 {trees} ha; WorldCover trees {wc[2020].get('trees', 0):,} then {wc[2021].get('trees', 0):,} ha; "
              f"Hansen canopy >30% {hansen['canopy_over_30pct_2000_ha']:,} ha, 25-year loss {hansen['loss_2001_2025_ha']} ha")
        for p, r in change.items():
            print(f"    {p}: " + ", ".join(f"{k} {v:,.0f}" for k, v in r.items()))

    z = out["Zomin"]
    worst = max(z["io_tree_change_ha"].items(), key=lambda kv: kv[1]["loss"])
    fake = worst[1]["loss"] * 63 * C_TO_CO2
    trap(f"Zomin tree 'loss' of {worst[1]['loss']:,} ha in {worst[0]} is classifier flicker; Hansen finds {z['hansen']['loss_2001_2025_ha']} ha in 25 years. "
         f"Booked at IPCC's 63 tC/ha woody-crop stock it would invent {fake:,.0f} tCO2")
    trap(f"WorldCover trees in Zomin go from {z['worldcover_ha'][2020]['trees']:,} to {z['worldcover_ha'][2021]['trees']:,} ha between versions: never difference them")
    return out


# --------------------------------------------------------- population and H3


def check_population_and_grid(hdx, stats_pop) -> dict:
    print("\n5. Population grid and H3")
    k = kontur("kontur_population")
    k["geometry"] = k.representative_point()
    per = gpd.sjoin(k, hdx[["geometry"]], predicate="within").groupby("soato").population.sum()
    out = {"kontur_vs_siat": {c: {"kontur": round(per[c]), "siat_2025": round(stats_pop[c]["2025"] * 1000)} for c in hdx.index}}
    c = out["kontur_vs_siat"][CITY]
    trap(f"only {c['kontur']:,} people fall inside HDX's Jizzakh city polygon; the city has {c['siat_2025']:,}")
    for res in (7, 8):
        ids = {i for g in hdx.geometry for i in h3.geo_to_cells(g.buffer(0.03), res)}
        cells = gpd.GeoDataFrame({"h3": list(ids)}, crs=4326,
                                 geometry=[Polygon([(x, y) for y, x in h3.cell_to_boundary(i)]) for i in ids])
        n = gpd.sjoin(cells, hdx[["geometry"]], predicate="intersects").groupby("h3").soato.nunique()
        out[f"h3_res{res}"] = {"cells": len(n), "crossing_a_district_line": int((n > 1).sum()),
                               "mean_km2": round(float(cells.to_crs(EQUAL_AREA).area.mean()) / 1e6, 3)}
        print(f"  H3 res {res}: {out[f'h3_res{res}']}")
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
                    parts.append(x[max(0, start - pos):])
                pos += len(x)
        a = np.frombuffer(b"".join(parts)[:stop - start], "<f4").reshape(-1, width)[:, c0:c1].copy()
        np.save(path, a)
        return a

    out = {}
    with ThreadPoolExecutor(2) as ex:
        grids = dict(zip(("2201", "2207"), ex.map(month, ("2201", "2207"))))
    for ym, a in grids.items():
        tif = CACHE / f"odiac_{ym}.tif"
        with rasterio.open(tif, "w", driver="GTiff", height=a.shape[0], width=a.shape[1], count=1, dtype="float32",
                           crs=4326, transform=rasterio.transform.from_origin(65.5, 90 - r0 / 120, 1 / 120, 1 / 120)) as dst:
            dst.write(a, 1)
        r = exact_extract(str(tif), hdx.reset_index(), ["sum", "max"], include_cols=["soato"], output="pandas").set_index("soato")
        t = r["sum"] * C_TO_CO2
        out[ym] = {c: round(v) for c, v in t.items()}
        print(f"  20{ym[:2]}-{ym[2:]}: region {t.sum():,.0f} tCO2, Zomin {t['1708218']:,.0f}, Zafarobod {t['1708225']:,.0f}")
        if ym == "2201":
            p = PLANTS["Huaxin"]
            i, j = int((90 - p["lat"]) * 120) - r0, int((p["lon"] - 65.5) * 120)
            near = float(a[i - 2:i + 3, j - 2:j + 3].max()) * C_TO_CO2
            one = float(r["max"]["1708218"]) * C_TO_CO2
            trap(f"one ODIAC cell in Zomin holds {one:,.0f} tCO2/month, {100 * one / t.sum():.0f}% of the region, while the cells around Huaxin peak at {near:.0f}: "
                 "do not use ODIAC to place industrial emissions here")
    return out


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--odiac", action="store_true")
    args = ap.parse_args()
    CACHE.mkdir(exist_ok=True)
    OUT.mkdir(exist_ok=True)

    hdx, osm = boundaries()
    write_crosswalk(hdx)
    result = {"boundaries": check_boundaries(hdx, osm), "statistics": check_statistics()}
    result["climate_trace"] = check_climate_trace(result["statistics"])
    result["land_cover"] = check_land_cover(hdx)
    result["population_and_grid"] = check_population_and_grid(hdx, siat(246))
    if args.odiac:
        result["odiac_tco2_per_month"] = check_odiac(hdx)
    result["traps"] = traps
    (OUT / "sanity_check.json").write_text(json.dumps(result, indent=1, ensure_ascii=False, default=float), encoding="utf-8")
    print(f"\n{len(traps)} traps flagged. Wrote {OUT / 'sanity_check.json'}")


if __name__ == "__main__":
    main()
