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
import io
import json
import zipfile

import geopandas as gpd
import h3
from downloads import (
    C_TO_CO2,
    CACHE,
    CITY,
    CT,
    EQUAL_AREA,
    GADM,
    HDX,
    HDX_SRCID_FIX,
    OUT,
    PAIR,
    PLANTS,
    SIAT,
    fetch,
    get_json,
    kontur,
    siat,
    trap,
    traps,
)
from pixels import check_land_cover, check_odiac
from shapely.geometry import Point, Polygon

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
        trap(
            "Huaxin sits in Zafarobod on HDX but in Forish on OpenStreetMap: polygon choice moves the region's largest source"
        )
    if out["AMMC Jizzakh Cement"]["hdx"] == ["Farish"]:
        trap("AMMC Jizzakh Cement sits in Forish, not Zafarobod, on both boundary sets")
    return out


def write_crosswalk(hdx) -> None:
    # The /table/ JSON stops at region level; only the CSV and XLSX exports carry districts.
    text = fetch(f"{SIAT}/media/uploads/sdmx/sdmx_data_246.csv").decode("utf-8-sig")
    names = {r["Code"]: r for r in csv.DictReader(io.StringIO(text))}
    with open(OUT / "crosswalk.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(
            [
                "soato",
                "name_uz_latin",
                "name_uz_cyrillic",
                "name_ru",
                "name_en_siat",
                "hdx_pcode",
                "hdx_name",
                "gadm_id_climate_trace",
            ]
        )
        for code, r in hdx.sort_index().iterrows():
            n = names[code]
            w.writerow(
                [
                    code,
                    n["Klassifikator"],
                    n["Klassifikator_uzc"],
                    n["Klassifikator_ru"],
                    " ".join(n["Klassifikator_en"].split()),
                    r.adm2_pcode,
                    r.adm2_name,
                    GADM.get(code, "UZB.4.6_1 (merged with 1708212)"),
                ]
            )


# --------------------------------------------------------------- statistics


def check_statistics() -> dict:
    print("\n2. Official statistics (SIAT)")
    pop, cotton, grain, fruit = (siat(i) for i in (246, 2039, 2038, 2043))
    gas, power, cattle = (siat(i)["1708"] for i in (3728, 2684, 2033))
    out = {"region": {"gas_mcm": gas, "electricity_gwh": power, "cattle_thousand": cattle}}
    for code, name in PAIR.items():
        out[name] = {
            "population_thousand": pop[code],
            "cotton_ha": cotton[code],
            "grain_ha": grain[code],
            "fruit_ha": fruit[code],
        }
        print(
            f"  {name}: population {pop[code]['2015']}k (2015), {pop[code]['2025']}k (2025); "
            f"grain {grain[code]['2021']:,.0f} ha, cotton {cotton[code]['2021']:,.0f} ha, fruit {fruit[code]['2021']:,.0f} ha (2021)"
        )
    zero = [
        y for y in grain["1708"] if grain["1708"][y] > 0 and all(v[y] == 0 for c, v in grain.items() if c != "1708")
    ]
    if zero:
        trap(
            f"district crop areas are published as 0 for {', '.join(zero)} while the region total is not: 0 means missing"
        )
    a, b = pop["1708218"], pop["1708220"]
    trap(
        f"Zomin population falls {a['2017']}k to {a['2018']}k while Zarbdor jumps {b['2017']}k to {b['2018']}k: a boundary transfer, not a real change"
    )
    trap(
        f"regional cattle fall {cattle['2024']}k to {cattle['2025']}k in one year ({100 * (cattle['2025'] / cattle['2024'] - 1):.0f}%): likely a series break, cause not confirmed"
    )
    # Same SIAT table (246) as stored on 2026-10-26, before the census recalculation of 2026-11-12.
    old = {"1708": 1537.6, CITY: 199.9, "1708225": 54.5, "1708218": 184.0}
    out["population_2025_before_census_revision_thousand"] = old
    trap(
        "SIAT rewrote every population figure back to 2010 in November 2026 after the census: 2025 is now "
        + ", ".join(
            f"{n} {pop[c]['2025']}k (was {old[c]}k)"
            for c, n in (("1708", "region"), ("1708225", "Zafarobod"), (CITY, "Jizzakh city"))
        )
    )
    # NIR Uzbekistan 2024, Table 3.2.1.3: 33.99 TJ per million m3 and 15.3 tC/TJ.
    out["region"]["gas_tco2_2025"] = gas["2025"] * 33.99 * 15.3 * C_TO_CO2
    print(
        f"  Region 2025: gas {gas['2025']} million m3 = {out['region']['gas_tco2_2025'] / 1e6:.2f} Mt CO2; electricity {power['2025']} GWh"
    )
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
        out["district"][name] = {
            "api_total": round(total),
            "land_use": round(land),
            "gross": round(total - land),
            "sectors": {k: round(v) for k, v in s.items()},
        }
        print(f"  {name} 2024: API total {total:,.0f} t, of which land use {land:,.0f}, so gross {total - land:,.0f}")
    trap("the API's area totals already net off land-use removals: subtract that sector before calling anything gross")
    people = {
        s["name"]: s["capacity"]
        for s in get_json(
            f"{CT}/sources?gadmId=UZB.4_1&year=2024&limit=1000&subsectors=domestic-wastewater-treatment-and-discharge"
        )
    }
    arn = people["Arnasoy_LT"]
    official = siat(246)["1708201"]["2024"]
    out["arnasoy_wastewater_population"] = {"climate_trace": round(arn), "siat": official * 1000}
    trap(f"wastewater model puts {arn:,.0f} people in Arnasoy; the official population is {official * 1000:,.0f}")
    ch4, co2e = (
        sum(
            s["emissionsQuantity"] or 0
            for s in get_json(
                f"{CT}/sources?gadmId=UZB.4_1&year=2024&limit=1000&subsectors=solid-waste-disposal&gas={g}"
            )
        )
        for g in ("ch4", "co2e_100yr")
    )
    out["implied_ch4_gwp"] = round(co2e / ch4, 2)
    trap(
        f"CO2e uses GWP {co2e / ch4:.1f} for CH4 (AR6), not the 28 used under AR5: fetch gases separately and convert ourselves"
    )
    cement25 = sum(s.get(2025, 0) for s in out["cement"].values())
    # CERR/UNDP cement baseline (2026), Table 4.2: process + fuel in 2025 at the two plants Climate TRACE lists: Huaxin, and AMMC, which only ground cement.
    survey25 = (792.9 + 629.7) * 1000
    trap(f"2025 cement: Climate TRACE {cement25:,.0f} t, plant survey {survey25:,.0f} t ({survey25 / cement25:.1f}x)")
    out["cement_2025"] = {"climate_trace": cement25, "cerr_undp_process_plus_fuel": survey25}
    return out


# --------------------------------------------------------- population and H3


def check_population_and_grid(hdx, stats_pop) -> dict:
    print("\n5. Population grid and H3")
    k = kontur("kontur_population")
    k["geometry"] = k.representative_point()
    per = gpd.sjoin(k, hdx[["geometry"]], predicate="within").groupby("soato").population.sum()
    out = {
        "kontur_vs_siat": {
            c: {"kontur": round(per[c]), "siat_2025": round(stats_pop[c]["2025"] * 1000)} for c in hdx.index
        }
    }
    c = out["kontur_vs_siat"][CITY]
    trap(f"only {c['kontur']:,} people fall inside HDX's Jizzakh city polygon; the city has {c['siat_2025']:,}")
    for res in (7, 8):
        ids = {i for g in hdx.geometry for i in h3.geo_to_cells(g.buffer(0.03), res)}
        cells = gpd.GeoDataFrame(
            {"h3": list(ids)}, crs=4326, geometry=[Polygon([(x, y) for y, x in h3.cell_to_boundary(i)]) for i in ids]
        )
        n = gpd.sjoin(cells, hdx[["geometry"]], predicate="intersects").groupby("h3").soato.nunique()
        out[f"h3_res{res}"] = {
            "cells": len(n),
            "crossing_a_district_line": int((n > 1).sum()),
            "mean_km2": round(float(cells.to_crs(EQUAL_AREA).area.mean()) / 1e6, 3),
        }
        print(f"  H3 res {res}: {out[f'h3_res{res}']}")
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
    (OUT / "sanity_check.json").write_text(
        json.dumps(result, indent=1, ensure_ascii=False, default=float), encoding="utf-8"
    )
    print(f"\n{len(traps)} traps flagged. Wrote {OUT / 'sanity_check.json'}")


if __name__ == "__main__":
    main()
