# Architecture and phased plan

## Changes to the specification I recommend

Live data argues for six changes. Everything else in the specification stands.

1. **Do not book tree loss from annual satellite maps.** The specification's transition rule, applied to the Esri maps, would record 4,126 ha of tree loss in Zomin in one year. Hansen finds 71 ha in 25 years. At the IPCC's 63 tC/ha for woody crops, that error alone would invent about 0.95 Mt CO2, more than Climate TRACE gives for both kilns together in 2024 (0.91 Mt).
2. **Count point sources once.** The specification defines district Scope 1 as everything inside the polygon, then asks the region to equal districts plus point sources. That counts the kilns twice. Use: district Scope 1 = area sources + its point sources, and region = sum of districts.
3. **Assign plants by where the stack stands.** Boundary sets disagree about Huaxin, so its site address decides until cadastre polygons arrive. The registered office is stored apart and moves nothing. (Revised 25 December 2026.)
4. **Move the kilns.** AMMC Jizzakh Cement plots in Forish, not Zafarobod, on every map tested. The Center should confirm.
5. **Backcast livestock from the region.** No district herd numbers are published, so district shares are an allocation and must be labelled as one.
6. **Rename `sink_offset_pct` to `removals_share_of_gross_pct`.** Calling it an offset contradicts the rule against offsets.

## Rebuilding 2015–2025

Regional totals come from official statistics. Satellites and models only spread them across districts, and fill sectors with no official number.

| Sector | Region total | Split to districts | History | Tier now |
|---|---|---|---|---|
| Cement process and fuel | Plant survey, 2025 | District of the stack | Huaxin: 2025 output × national cement output, capped at capacity, zero before 2020. AMMC: Climate TRACE output for 2021–2024, their average before that, zero kiln CO2 in 2025 | 2 in 2025, 1 before |
| Gas in buildings and small industry | SIAT gas, from 2010 | Population × share of dwellings with gas | Measured regional series | 2 region, 1 district |
| Electricity (Scope 2) | SIAT, from 2016 | Population, cement plants separate | 2015 by population trend | 2 region, 1 district |
| Road transport | National inventory × Jizzakh's share of private cars | Population | 2022 rate per car held to 2025 | 1 |
| Livestock | SIAT herds, from 2011 | District milk output (cows) and meat output (other animals), 2026 | Measured. 2025 flagged as a break | 2 region, 1 district |
| Crops and fertiliser | National fertiliser nitrogen × share of irrigated area | District crop area, 2015–2021 | 2022 on: hold district shares, use the region's total | 1 |
| Waste | National inventory, landfill and wastewater, per resident | Population | 2022 rate held to 2025. SIAT's collected tonnage jumps about eightfold in 2018, so it is not used | 1 |
| Land use | Next section | District | 2015–2025 | 1 |

**Joining old and new series.** For `t < t0`, multiply the proxy by `R = measured / proxy` in the overlap. IPCC guidance prefers several overlap years, because one year can mislead. So a one-year ratio is allowed, but it is marked and carries a wider band. The two proxy years come from one series, so a bias they share cancels and is not counted twice. The band holds the measurement's own error and the proxy's year-to-year noise.

Three limits on that rule:

- It never applies to point sources, which follow capacity.
- It never crosses a boundary change. Zomin and Zarbdor are rebuilt as one unit, then split by their 2018 shares.
- It uses one dated copy of each source. SIAT rewrote 16 years of population in one day.

**Kiln emissions** keep process and fuel CO2 apart, so gas data can later replace the fuel half without touching the other. Huaxin's 2025 fuel is solid, so it takes nothing from regional gas. While a kiln ran on gas (Huaxin to 2021, AMMC to mid-2024), that gas is booked at the kiln and taken out of the regional total.

## Land use in a dry region

- **Annual crops:** zero net CO2, always. Fertiliser N2O is counted under agriculture.
- **Mountain forest:** hold a fixed tree mask (Hansen canopy and WorldCover 2021 agreeing). Book loss only where Hansen reports it. Growth applies only to that mask, at a rate from the national inventory.
- **Orchards:** use official fruit area, which grew from 13,964 ha in 2015 to 23,829 ha in 2024 across the region. New orchards gain 2.1 tC/ha a year (IPCC default, ±75%). Cleared orchards lose their accumulated stock.
- **Saxaul and shrubland:** the national inventory gives growth rates (0.22 and 0.40 tC/ha a year). Flux stays excluded until there is a reliable map of where they grow.
- **Soil carbon:** listed as excluded.
- **Check:** interpret about 200 sample points per district on high-resolution images. Without that step, land-use numbers should be shown as indicative.

A two-year persistence filter helps but does not rescue the annual maps. It still leaves 1,266 ha of false loss in Zomin for 2020–2021.

**Growth rate for juniper: 0.15 tC/ha a year**, from the national inventory for 1990–2022, Table 6.10. The combined range there is ±91%.

## Below the district

| Option | For | Against | Decision |
|---|---|---|---|
| H3 hexagons | Even cells, quick to map, population already published on them | They cross district lines; parents do not contain children exactly | **Display layer** |
| Rasters | Keep the source's own detail | Heavy to query, awkward to audit | Processing only |
| Mahallas | What officials act on, and how utilities will report | No open polygons found | Add when the cadastre supplies them |

**Preventing double counting at borders.** 984 of the 24,660 resolution 8 cells that touch Jizzakh cross a district line, as do 360 of 3,659 at resolution 7. So the stored unit is a *fragment*: one hexagon cut by one district. Fragments add up exactly to districts. A hexagon on the map is the sum of its fragments, and resolution 7 is computed from fragments too, not from resolution 8.

**What we show at hexagon level:** buildings, land cover and point sources. Livestock, waste and transport stop at the district, and the passport says so.

## Stack

PostgreSQL 16 with PostGIS and Alembic; Python 3.12 with uv, SQLAlchemy 2, Pydantic 2, GeoPandas, rasterio and exactextract; FastAPI; Martin for map tiles; React, TypeScript, Vite, MapLibre and ECharts. I chose Martin over TiPg because the API already covers feature queries, so only fast tiles are needed. Drop `ghgpy`, whose licence forbids commercial use, and write the small calculation module ourselves.

## Schema

The seven tables in the specification stay. Changes:

| Table | Change | Reason |
|---|---|---|
| `source_snapshots` (new) | URL, date fetched, checksum, licence, stored file | Sources rewrite history |
| `spatial_unit_versions` (new) | Geometry with `valid_from`, `valid_to`, boundary set | Zomin and Zarbdor changed; HDX will be replaced |
| `spatial_fragments` (new) | Hexagon × district, geometry, area | Exact totals at borders |
| `point_sources` | `reporting_district_id`, `assignment_basis` | Cadastre polygon first, then this physical district. `legal_district_id` is never used for emissions |
| `activity_observations` | `mass_t` per gas; `snapshot_id`; `allocation_method`; `is_series_break` | Convert to CO2e late; show what is allocated |
| `activity_observations` | Rule: a row belongs to an area or to a point source, never both | Stops double counting in the database itself |
| `emission_factors` | Warming potentials stored as rows by IPCC report; mass factors carry none | One switch between AR5 and AR6 |
| `carbon_passports` | Frozen per run; `removals_share_of_gross_pct` | Audit trail |

Missing values are stored as null with a reason, never as zero.

## Map concept

An inspection tool: the map fills the screen, controls sit on the left, and a district opens as a panel on the right.

```
+--------------+--------------------------------+----------------------+
| LAYERS       |                                | ZAFAROBOD      2025  |
| (o) Scope 1  |                                | Scope 1      T2  ±   |
| ( ) Scope 2  |            district            | Scope 2      T1  ±   |
| ( ) Land use |          or hexagon map        | Land use     T1  ±   |
| ( ) Net      |                                | Net territorial  ±   |
| [x] Plants   |            ◆ Huaxin            |----------------------|
|              |                                | 2015–2025 with band  |
| Year  <2025> |                                | method change marked |
| Run   v0.1   |                                |----------------------|
| Legend, unit |                                | Not included · Sources|
+--------------+--------------------------------+----------------------+
```

- Gross layers use one-hue scales. Land use and net use a two-sided scale centred on zero. All are safe for colour-blind readers.
- The four figures are always separate lines, each with a tier badge and a range. Stock and vegetation cover sit apart, under "Environment".
- Plants are drawn to scale by emissions, and the panel shows each district with and without them.
- The time chart breaks its line where the method changes. Allocated values are hatched on the map.
- Every figure opens its source, date, factor and method.
- Numbers use tabular figures. Uzbek, Russian and English names come from the crosswalk.
- Air quality never appears in greenhouse gas totals. If shown, it is a separate reference layer.

## Phases

Times are my own working time and rough. This discovery pass took about 20 minutes. Waiting for data, access or review is extra.

| Phase | Delivers | Time | Needs from people |
|---|---|---|---|
| 1. Schema and calculations | Migration, factor table, splicing, backcast, land-use module, tests for the four rules | 20–30 min | Sign-off on this plan |
| 2. First baseline | Loaders with stored snapshots, 13 district passports for 2015–2025, comparison with Climate TRACE | 45–60 min | EDGAR back online (after 3 January), optional |
| 3. API and map | FastAPI, tiles, map and passport panel, checked in a browser, up to two critique rounds | 60–90 min | None |
| 4. Official data | Importers for utility and facility files, re-splicing, change report between runs | 30–45 min | A sample file from the Center |
| 5. Land-use validation | Sample-point tool and accuracy report | 20–30 min | Someone who knows the terrain, to label points |

## What to ask the Center for

1. ~~Kiln dates and the "Jizzakh Cement MCJ" entry.~~ The Center does not know (25 December 2026). Satellite evidence is used instead. The survey's authors at CERR could still settle "MCJ".
2. Cadastre polygons for the 13 districts, Jizzakh city first.
3. The annual grid emission factor.
4. Standing carbon per hectare of juniper. The inventory gives two figures that disagree: 100 t of dry matter (p. 187) and 29 m³ of wood (p. 182).
5. District livestock numbers from the January 2026 agricultural census.
6. Which bylaw or template under Law O'RQ-1073 governs recurring facility emissions reports. Resolution 234 does not.
