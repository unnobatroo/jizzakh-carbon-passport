"""Where the discovery check reads its numbers, and the places it asks about."""

from __future__ import annotations

import csv
import gzip
import io
import json
import urllib.request
from pathlib import Path

import geopandas as gpd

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
    "1708201": "UZB.4.1_1",
    "1708204": "UZB.4.2_1",
    "1708215": "UZB.4.3_1",
    "1708235": "UZB.4.4_1",
    "1708209": "UZB.4.5_1",
    "1708212": "UZB.4.6_1",
    "1708223": "UZB.4.7_1",
    "1708228": "UZB.4.8_1",
    YANGIOBOD: "UZB.4.9_1",
    "1708225": "UZB.4.10_1",
    "1708220": "UZB.4.11_1",
    "1708218": "UZB.4.12_1",
}
# Global Energy Monitor wiki pages, coordinates marked "exact", read 2026-12-25.
PLANTS = {
    "Huaxin": {"lat": 40.305860, "lon": 67.690016, "start": 2020, "ct_id": 42547279},
    "AMMC Jizzakh Cement": {"lat": 40.350577, "lon": 67.594571, "start": 2014, "ct_id": 42547314},
}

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
    return {
        r["Code"]: {y: float(v) for y, v in r.items() if y[:2] in ("19", "20") and v}
        for r in rows
        if r["Code"].startswith("1708")
    }
