# Project Specification: Jizzakh Region Carbon Emissions Passport Platform

> **Approved changes, 25 and 26 December 2026.** These override the text below. Reasons are in [discovery/03-architecture-and-plan.md](discovery/03-architecture-and-plan.md).
>
> 1. Annual satellite maps never book tree loss. Only Hansen, field, cadastre or image-interpretation evidence does.
> 2. District Scope 1 = area sources + its point sources. Region = sum of districts.
> 3. A plant's emissions belong to the district where its stack stands. `reporting_district_id` records that district by hand until a cadastre polygon contains the stack. The registered office is `legal_district_id` and never moves emissions.
> 4. AMMC Jizzakh Cement is in Forish, not Zafarobod, until the Center confirms.
> 5. District livestock is allocated from the regional total and labelled so.
> 6. `sink_offset_pct` is now `removals_share_of_gross_pct`.
> 7. Resolution 234 sets up environmental review. It has no recurring facility GHG form, so build no parser for one. Facility data stays generic until the Center names the bylaw or template under Law O'RQ-1073.
> 8. `uncertainty_pct` is split into `uncertainty_low_pct` and `uncertainty_high_pct`, plus `allocation_uncertainty_pct` for the error of sharing a regional total.
> 9. The AMMC-built plant only ground clinker in 2025, so it has no kiln CO2 that year. Its kiln ran until about June 2024. The 496.9 kt once attributed to it belongs to "Jizzax sement" MCHJ ("Jizzakh Cement MCJ" in the survey), a third, coal-fired plant in Forish that started in August 2024.
> 10. The grid factor changes by year: 0.569 to 2023, 0.494 in 2024, 0.456 in 2025, a placeholder until an official one. Never use Ember's life-cycle intensity for Scope 2.
> 11. Forest stock is 20.7 tC/ha. Orchards keep the IPCC 2006 values, with the 2019 values plus roots as the low end and the overstatement named.
> 12. A site without a figure is shown with its `missing_reason`, never as zero. The Gallaorol compressor station is a note with a link to Carbon Mapper: no tonnes, no plume shapes.

## 1. Mission & Product Scope
Build an open-source, auditable subnational greenhouse gas (GHG) inventory framework, spatial database, ETL pipeline, API, and multi-layer map UI for **Jizzakh Region, Uzbekistan** (13 Admin-2 units: Jizzakh city + 12 districts: Arnasoy, Bakhmal, Dustlik, Forish, Gallaorol, Mirzachul, Pakhtakor, Sharof Rashidov, Yangiobod, Zafarobod, Zarbdor, Zomin), with sub-district resolution via an Uber H3 hexagonal grid.

**Why this exists:** Our partner (the National Center for Climate Change in Tashkent) lacks multi-year historical district-level utility and emissions archives. Your architecture must solve this immediately by building a **two-tier hybrid pipeline**:
1. **Open-Data Baseline (Tier 1 / Reconstructed, 2015 to 2025):** Reproducible today from satellite, global gridded, and open statistical sources.
2. **Authoritative Upgrade Path (Tier 2/3 / Measured, 2024/2025+):** Seamlessly ingests official Uzbek regional statistics, facility GHG filings, and anonymized utility aggregates as they become available, splicing historical trends onto measured data without breaking schemas or creating artificial cliffs.

---

## 2. Non-Negotiable Scientific & Accounting Guardrails (Read Before Designing)

1. **NEVER calculate "net emissions" as `gross_emissions - total_green_area`.**
   * *Why:* In Jizzakh (Mirzachul, Pakhtakor, Dustlik, Zarbdor, Sharof Rashidov), most satellite greenness (NDVI) is irrigated annual cropland (cotton, wheat, alfalfa). Annual crops absorb CO2 in spring and release it after harvest, yielding ~0 net annual sequestration (and net positive emissions once nitrogen fertilizer N2O and irrigation pumping are counted). Mature mountain juniper forests (Zomin/Bakhmal) hold large carbon *stocks* (tC), not massive annual *removals* (tCO2/yr).
   * *Required design:* Every Carbon Passport must store and display four distinct figures, never one opaque blended score:
     * `gross_scope1_tco2e`: Direct territorial emissions inside the polygon.
     * `gross_scope2_tco2e`: Grid-supplied electricity emissions (kept strictly separate so thermal power plant Scope 1 is never double-counted with district Scope 2 when rolling up regionally).
     * `lulucf_net_flux_tco2e`: Annual net removals (negative) or land-use losses (positive) calculated strictly from **land-cover class growth factors and year-over-year land-cover transitions** (e.g., orchard/tree loss to built-up/bare land triggers a carbon stock loss spike converted via `44/12`).
     * `net_territorial_tco2e`: `gross_scope1_tco2e + lulucf_net_flux_tco2e`.
     * Store `biomass_carbon_stock_tc` and `vegetation_cover_pct` as separate environmental indicators, never as annual offsets.

2. **NEVER rely on utility meters alone (IPPU Process Emissions Rule).**
   * *Why:* China's municipal "Carbon Account" platforms (e.g., Huzhou/Zhejiang) leaned on utility meters and systematically undercounted industrial process emissions, giving heavy emitters artificially good ratings. Zafarobod district hosts major cement kilns (Huaxin Cement Jizzakh and AMMC Jizzakh Cement Plant) emitting nearly 1 Mt CO2e/yr combined. Process CO2 from limestone calcination must be tracked as **explicit `POINT` sources**, never smeared uniformly across a district polygon.

3. **NEVER glue global proxy history directly onto local measured data.**
   * *Why:* Switching methods in 2025 creates a fake emission cliff. Implement **IPCC 2006 / 2019 Refinement Volume 1, Chapter 5 (Time Series Consistency)** splicing:
     * **Overlap Splicing:** When real measured data exists for overlap year `t0`, compute `R = E_measured(t0) / E_proxy(t0)` and scale historical proxy years `t < t0` by `R`.
     * **Surrogate Backcasting:** For agriculture (livestock/fertilizer) and residential sectors, backcast using local physical drivers (SIAT district livestock, crop area, population).
     * **Commissioning-Year Masking:** Point sources must store `commissioning_year` and `capacity_timeline`; pre-commissioning years must be strictly `0`, never blindly backcasted.

4. **NEVER overwrite historical inventory rows or hardcode emission factors.**
   * All emission factors must live in a versioned database table with `valid_from`, `valid_to`, `gwp_ar_version` (AR5 for UNFCCC BTR compliance, configurable to AR6), and `source_ref`.
   * Every observation row must tag `data_tier` (`1` = downscaled proxy, `2` = metered aggregate / remote sensing, `3` = verified facility report), `series_method` (`measured`, `spliced_overlap`, `spliced_surrogate`, `uncalibrated_proxy`), `inventory_run_id`, and `uncertainty_pct` so the UI renders honest confidence bands.

5. **NEVER invent fake government APIs or fake emission factors.**
   * Clearly distinguish verified inputs from assumptions. Where Uzbekistan national NID factors (natural gas NCV, annual Grid Emission Factor, semi-arid Central Asian woody removal factors) are pending from Uzhydromet, load documented IPCC Tier 1 defaults explicitly flagged as `placeholder_ipcc_default` so they can be swapped via SQL/config without code changes.

---

## 3. Legal, Methodological & International Benchmarks

Use these exact standards and real-world implementations as architectural references:

* **Uzbekistan Law No. O'RQ-1073 (*On Limiting Greenhouse Gas Emissions*, July 7, 2025):** Legal foundation for national MRV, emission reduction targets, and a carbon unit registry.
  * Source: https://gov.uz/en/imv/news/view/67755
* **Uzbekistan Cabinet of Ministers Resolution No. 234 (May 11, 2026):** Introduces updated EIA mechanisms and mandatory facility-level GHG accounting and quarterly reporting. Design the `point_sources` and `activity_observations` tables to ingest these filings as Tier 3 data.
  * Source: https://gov.uz/en/ecoekspertiza/news/view/202632
* **GHG Protocol GPC v1.1 (Global Protocol for Community-Scale GHG Inventories) & C40 CIRIS:** Adopt GPC BASIC+ sector structure (Stationary Energy, Transportation, Waste, IPPU, AFOLU) and strict Scope 1 / Scope 2 separation.
  * GPC: https://ghgprotocol.org/ghg-protocol-cities
  * CIRIS: https://www.c40knowledgehub.org/s/article/City-Inventory-Reporting-and-Information-System-CIRIS?language=en_US
* **IPCC 2019 Refinement to the 2006 Guidelines (Vol. 1 Ch. 5 Time Series Consistency & Uncertainty):** Governing rules for splicing, recalculation versioning, and uncertainty propagation.
  * Overview: https://www.ipcc.ch/site/assets/uploads/2019/12/19R_V0_01_Overview.pdf
* **UK DESNZ Local Authority GHG Statistics + UKCEH LULUCF Model:** Best open district-level benchmark. Copy two patterns: (a) gridded land-use transition tracking for LULUCF rather than static green area, and (b) explicit scope exclusions (document what is excluded rather than fabricating spatial splits).
  * Source: https://www.gov.uk/government/statistics/uk-local-authority-and-regional-greenhouse-gas-emissions-statistics-2005-to-2024
* **South Korea Gyeonggi Climate Platform:** Best spatial UX benchmark. Copy its separated, queryable map layers (Carbon Spatial Emissions Map, Carbon Absorption/Sink Map, Point-Source Hotspots, Land-Use Change Alerts) using open Sentinel-2 and Climate TRACE inputs.
  * Source: https://climate.gg.go.kr/cps?climate-lang=en
* **CEADs (Carbon Emission Accounts and Datasets):** Reference for multi-sector subnational inventory tables in emerging economies.
  * Source: https://www.ceads.net/

---

## 4. Data Sources (v1 Open Baseline vs. v2 Gov Upgrade)

### Build v1 Today (Open & Programmatic)
1. **Administrative Boundaries (Admin 0 to 2):** HDX COD-AB Uzbekistan (OCHA/FAO, Jan 2026, GeoJSON/SHP, CC BY-IGO). Filter to Jizzakh region's 13 Admin-2 units and map to Uzbekistan `SOATO/MHOBT` codes.
   * URL: https://data.humdata.org/dataset/cod-ab-uzb
2. **Industrial Point Sources (2015 to 2026):**
   * **Climate TRACE v6** (CC BY 4.0): Asset-level coordinates and modeled CO2e (includes Huaxin Cement Jizzakh and AMMC Jizzakh Cement Plant). API base: `https://api.climatetrace.org/v6` | Downloads: https://climatetrace.org/data
   * **Global Energy Monitor (Global Cement and Concrete Tracker, July 2026 release):** Plant kiln technology (dry/wet), capacities, ownership, and operating status to avoid backcasting unbuilt plants.
     * URL: https://globalenergymonitor.org/projects/global-cement-concrete-tracker
3. **Historical Gridded Emissions (Backcast Priors):**
   * **EDGAR 2026 GHG (1970 to 2025, 0.1 deg NetCDF by IPCC sector & gas):** Clip global gridmaps to Jizzakh districts (note: EDGAR's pre-cut NUTS2 CSV excludes Uzbekistan, so clip rasters directly).
     * URL: https://edgar.jrc.ec.europa.eu/report_2026
   * **ODIAC2025 (2000 to 2024, 1 km monthly fossil CO2 GeoTIFFs):** High-res spatial proxy for urban/industrial fossil fuel distribution.
     * URL: https://db.cger.nies.go.jp/dataset/ODIAC/
4. **Vegetation, Land Cover & Forest Carbon Flux:**
   * **Google Dynamic World V1 (June 2015 to present, 10m Sentinel-2, 9 classes):** PRIMARY source for year-over-year land-cover transitions because it uses a consistent model across the entire 2015 to 2026 archive.
     * Catalog: https://developers.google.com/earth-engine/datasets/catalog/GOOGLE_DYNAMICWORLD_V1 | Portal: https://dynamicworld.app/
   * **ESA WorldCover 10m (2020/2021) via Microsoft Planetary Computer STAC:** Useful static structural baseline via COGs (`https://planetarycomputer.microsoft.com/api/stac/v1/collections/esa-worldcover`). **Caveat:** Never compute 2020-to-2021 land change by differencing WorldCover v100 and v200 because algorithm changes confound real land-use change.
     * URL: https://planetarycomputer.microsoft.com/dataset/esa-worldcover
   * **Global Forest Watch Forest GHG Net Flux (Harris et al. 2021 / Gibbs et al. 2025, 30m, 2001 to 2025):** Reference for dense forest stands (>30% canopy, >5m height, e.g., Zomin). **Caveat:** Misses sparse shrubland, saxaul, and cropland; treat as a forest-only cross-check.
     * URL: https://data.globalforestwatch.org/datasets/gfw::forest-greenhouse-gas-net-flux
5. **Uzbekistan Open Statistical APIs:**
   * **SIAT Statistics Portal & SDMX JSON API:** Regional electricity supply, demographics, livestock, and sown crop areas (example no-auth JSON endpoint: `https://api.siat.stat.uz/sdmx/3167/table/`).
     * Portal: https://siat.stat.uz/
   * **Uzbekistan Open Data Portal:** 13,100+ agency datasets (`https://data.egov.uz/apiPartner`).
     * Portal: https://data.egov.uz/eng

### Upgrade Path v2 (Design Ingestion Adapters & Schemas Now, Populate Later)
* **Digital Government IIP (Inter-Agency Integration Platform):** Design clean CSV/JSON ingestion adapters expecting **monthly anonymized district/mahalla aggregates** (grouped by `SOATO` code + tariff class, zero household PII) from `ASKUG` (Hududgazta'minot natural gas), `ASKUE` (Hududiy elektr tarmoqlari electricity), and `UzWater` (O'zsuvta'minot water volumes for wastewater CH4/N2O).
* **Official Mahalla Polygons:** Keep `spatial_units.unit_type` extensible (`region`, `district`, `h3_res7`, `h3_res8`, `mahalla`) so official Cadastre Agency (*Kadastr*) polygons plug in later without schema migrations.

---

## 5. Open-Source Projects & Technical Stack to Use

Inspect and reuse these battle-tested open-source tools rather than reinventing geospatial/accounting primitives:

* **Domain Reference Architecture:**
  * `Open-Earth-Foundation/CityCatalyst` (GPC-compliant city GHGI data flows & baseline modeling): https://github.com/Open-Earth-Foundation/CityCatalyst
  * `iClimate/ghgpy` (IPCC 2006 + 2019 Refinements Python GHG engine with `UNumber` uncertainty propagation): https://github.com/iClimate/ghgpy
  * `climatetracecoalition/climate-trace-tools` (Official Python client for Climate TRACE v6 API): https://github.com/climatetracecoalition/climate-trace-tools
* **Database & Spatial Indexing:**
  * **PostgreSQL 16 + PostGIS** (source of truth) + **Alembic** migrations.
  * `uber/h3-py` (H3 Res 7 ~5.16 km2 rural, Res 8 ~0.74 km2 urban/industrial): https://github.com/uber/h3-py
* **Geospatial ETL (Python 3.12+, `uv`, Pydantic v2, SQLAlchemy 2.0):**
  * `isciences/exactextract` (C++ area-weighted raster zonal statistics; use instead of naive pixel-centroid sampling for H3 hexes): https://github.com/isciences/exactextract
  * `stac-utils/pystac-client` + `planetary-computer` + `rasterio` + `geopandas` (stream Cloud Optimized GeoTIFFs without downloading global archives): https://github.com/stac-utils/pystac-client
* **API & Map Tile Serving:**
  * **FastAPI** (Passport REST API, OpenAPI 3.1 contract, recalculation triggers).
  * `maplibre/martin` (Rust PostGIS -> MVT vector tile server): https://github.com/maplibre/martin OR `developmentseed/tipg` (Python/FastAPI OGC Features + MVT server for PostGIS): https://github.com/developmentseed/tipg
  * `developmentseed/titiler` (optional dynamic COG/STAC raster tile service; install namespace packages like `titiler.core` / `titiler.application`, not the deprecated `titiler` metapackage): https://github.com/developmentseed/titiler
* **Frontend (Multi-Layer Gyeonggi-Style Map):**
  * **React + TypeScript + Vite** with `maplibre/maplibre-gl-js` (https://github.com/maplibre/maplibre-gl-js) for interactive choropleth districts, H3 hex grids, point-source markers, and Recharts/ECharts for 2015 to 2025 time-series charts with uncertainty bands.

---

## 6. Required Database Schema (Core Tables)

Implement these 7 normalized tables in PostGIS (SRID 4326 for storage, UTM Zone 42N / EPSG:32642 or equal-area projection for hectare area math):

1. `spatial_units`: `id`, `unit_type` (`region`, `district`, `h3_res7`, `h3_res8`, `mahalla`), `code` (`soato` or `h3_index`), `name_en`, `name_uz`, `parent_id`, `geom` (`MultiPolygon`), `area_ha`.
2. `point_sources`: `id`, `name`, `sector`, `subsector`, `spatial_unit_id`, `h3_res8_code`, `geom` (`Point`), `commissioning_year`, `decommissioning_year`, `capacity_timeline` (`JSONB`), `external_ids` (`JSONB` for Climate TRACE / GEM / Res. 234 IDs).
3. `emission_factors`: `id`, `sector`, `activity_type`, `gas`, `value`, `unit`, `gwp_ar_version`, `uncertainty_pct`, `is_placeholder_default`, `source_ref`, `valid_from`, `valid_to`.
4. `inventory_runs`: `id`, `version_tag`, `created_at`, `methodology_notes`, `is_published`.
5. `activity_observations`: `id`, `inventory_run_id`, `spatial_unit_id`, `point_source_id` (nullable), `year`, `month` (nullable), `gpc_sector`, `scope` (`scope_1`, `scope_2`, `lulucf`), `gas`, `activity_value`, `activity_unit`, `emissions_tco2e`, `data_tier` (`1`, `2`, `3`), `series_method` (`measured`, `spliced_overlap`, `spliced_surrogate`, `uncalibrated_proxy`), `uncertainty_pct`, `source_ref`.
6. `land_cover_metrics`: `id`, `inventory_run_id`, `spatial_unit_id`, `year`, `tree_ha`, `shrub_ha`, `grass_ha`, `crop_ha`, `built_ha`, `water_ha`, `bare_ha`, `ndvi_p90`, `tree_to_non_tree_loss_ha`, `biomass_stock_tc`, `lulucf_flux_tco2e`, `source_ref`.
7. `carbon_passports` (materialized view or immutable snapshot table per `inventory_run_id`, `spatial_unit_id`, `year`):
   * `gross_scope1_tco2e`, `gross_scope2_tco2e`, `lulucf_net_flux_tco2e`, `net_territorial_tco2e`
   * `sink_offset_pct`, `tco2e_per_capita`, `tco2e_per_km2`, `vegetation_cover_pct`, `biomass_stock_tc`
   * `uncertainty_low_tco2e`, `uncertainty_high_tco2e`
   * `tier_breakdown_json` (percentage of total emissions by Tier 1 / 2 / 3)
   * `exclusions_json` (explicit list of sectors excluded at that spatial scale)

---

## 7. Engineering Workflow & Claude Execution Rules

Follow these working standards strictly:
* **Build in vertical slices, not empty boilerplate.** Every milestone must run end-to-end with real Jizzakh data (or deterministic local fixture subsets when offline) and pass `pytest`.
* **Write unit tests for every scientific invariant:**
  1. Regional Scope 1 rollup equals the sum of district Scope 1 + point sources (never includes Scope 2).
  2. Annual cropland contributes `0` net CO2 removal in LULUCF calculations.
  3. Point-source emissions equal `0` for any year `< commissioning_year`.
  4. Overlap splicing produces zero discontinuity at `t0` and propagates uncertainty accurately.
* **Docker Compose reproducibility:** One `docker compose up` starts PostGIS, `martin` (or `tipg`), FastAPI backend, and the React/MapLibre frontend.
* **Clean modular repository layout:**
  * `/db` (Alembic migrations, SQL views, seed emission factors)
  * `/etl` (modular ingestors: `boundaries.py`, `h3_grid.py`, `climatetrace.py`, `siat.py`, `landcover_stac.py`, `splicing.py`, `lulucf.py`, `utility_iip_adapter.py`)
  * `/api` (FastAPI + Pydantic v2 schemas: `/api/v1/passports/{code}?year=2025&run=latest`, `/api/v1/passports/{code}/timeseries`, `/api/v1/point-sources`, `/api/v1/layers/geojson`)
  * `/web` (React + TypeScript + MapLibre GL JS with layer toggles: Gross Scope 1, Scope 2, LULUCF Sink/Source, Net Balance, Point Sources, plus a district passport drawer showing tier confidence and uncertainty bands)
  * `/tests` (pytest suite covering accounting invariants, splicing math, and API contracts)

---

## 8. Immediate First Step (Start Here)
Before writing the full codebase:
1. Propose the exact repository tree, `pyproject.toml` dependencies, and `docker-compose.yml`.
2. Write the complete PostgreSQL + PostGIS DDL migration (`001_initial_schema.sql`) and seed the initial versioned IPCC Tier 1 emission factor table (clearly flagging Uzbek NID placeholders).
3. Implement and test the **IPCC Overlap Splicing + Surrogate Backcasting + LULUCF Transition calculation module** (`/etl/calc_engine.py`) with a full `pytest` suite proving all 4 scientific invariants.

Pause after Step 3 so I can review the schema and math before we wire up the live HDX, Climate TRACE, SIAT, and Planetary Computer ingestors.

---

## Open-Source UI & Visual Assets
- Use only permissive open-source UI components, design elements, charts, fonts, and map assets (MIT, ISC, Apache-2.0, BSD, CC0, SIL OFL). No proprietary SDKs, paid icon packs, Mapbox API-key basemaps, or GPL/AGPL UI kits.
- Preferred open-source defaults (only add what native HTML/CSS cannot cover cleanly):
  - **UI primitives:** Native HTML/CSS first (`<dialog>`, Popover API, `<details>`), or headless MIT primitives (Radix / Base UI / shadcn) only for complex controls.
  - **UI & map icons:** Vector SVGs only: `lucide` (ISC) for interface icons, `maki` (CC0) or minimal inline SVGs for MapLibre map symbols.
  - **Basemaps:** `OpenFreeMap` or `Protomaps` (BSD-3 code, CC0 styles, ODbL OSM attribution; zero API-key lock-in).
  - **Charts:** `Apache ECharts` (Apache-2.0) or `Observable Plot` (ISC) for time series with uncertainty bands.
  - **Fonts:** Open-source OFL fonts (self-hosted via `@fontsource/*`, e.g., Schibsted Grotesk, rather than hard-requiring external font CDNs).
- **Real photographs only for scenery and places:** Whenever the UI shows Jizzakh landscapes, districts, cities, forests (like Zomin), Aidar-Arnasay, or industrial sites, always use real photographs (openly licensed sources like Wikimedia Commons with proper attribution, or real photos I provide). Never use AI-generated images to depict real places or scenery. Openly licensed photographs, including CC BY and CC BY-SA, are allowed with attribution, although those licenses are not in the UI list above.
- **Nano Banana Pro for cute characters and small elements only:** Reserve Nano Banana Pro for small decorative touches, spot illustrations, or cute character elements (for example: empty states, missing-data states, small onboarding/methodology accents). Keep them light and restrained so they add personality without competing with the map or data tables. Do not hardcode crude placeholder SVGs or stock URLs in their place. Whenever a slot genuinely calls for one, pause and give me the exact asset brief (file path, aspect ratio and pixel dimensions, palette/background hexes, style, composition, what to leave empty, and transparent vs. solid background; no baked-in text unless requested) and I will generate it and drop it into the repo.
- **Open-source vector SVGs for functional UI:** Keep all standard UI icons and MapLibre map symbols as crisp open-source SVGs (`lucide`, `maki`, or minimal inline SVGs). Never generate UI icons or fake data charts as raster images.
