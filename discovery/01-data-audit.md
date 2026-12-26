# Live data audit

Tested on 25 December 2026 against Jizzakh Region. "Works" means the source returned Jizzakh numbers without a login.

## Summary

| Source | Result | Finest unit for Jizzakh | Years | Use |
|---|---|---|---|---|
| SIAT statistics | Works | 13 districts for some tables, region for energy and livestock | 2010–2026 | Main driver of the reconstruction |
| HDX boundaries | Works, with faults | 13 districts | One edition, Jan 2026 | Starting geometry, to be replaced |
| Climate TRACE v7 | Works | 12 GADM units, 2 kilns, 4 landfills | 2021–2025 | Cross-check and gap filler |
| CERR/UNDP cement baseline | Works (PDF) | Plant | 2025 | Best cement numbers available |
| Global Energy Monitor | Works (wiki pages) | Plant | Start years, capacity | Commissioning years |
| Esri/Impact Observatory land cover | Works | 10 m | 2017–2025 | Crop and built-up area, **not** tree change |
| ESA WorldCover | Works | 10 m | 2020, 2021 | One static baseline (2021) |
| Hansen Global Forest Change | Works | 30 m | Loss 2001–2025 | Tree loss check |
| ODIAC2025 | Works, misleading here | 1 km, monthly | 2000–2024 | Region-level trend only |
| Kontur population | Works | H3 resolution 8 | Current | Placing people inside districts |
| eko-nazorat.uz | Partly public | Stations, Jizzakh city | Live | Context, no greenhouse gas data |
| EDGAR 2026 | **Offline** | not tested | not tested | Retest after 3 January |
| Dynamic World | Works, needs a Google Earth Engine account | 10 m | 2016–2025 (2015: 9 scenes) | **Not** tree change; see below |
| Sentinel-2 `ndvi_p90` | Works, same account | 10 m | 2019–2025 in surface reflectance | Greenness indicator, never a flux |
| Global Forest Watch net flux | **Pixel data needs an API key** | not tested | 25-year total | Optional |
| Open Data Portal API | **Needs an access token** | not tested | not tested | Low priority |
| Resolution 234 official text | Blocked (403) on gov.uz | not applicable | not applicable | Read in full from a copy Jalol supplied |

## Uzbek sources

### SIAT (stat.uz)

The strongest source found. The catalogue lists 3,277 tables. I scanned the 704 that looked relevant, and 123 of them carry district rows.

- **District level, 2010 onward:** population, dwellings with gas and heating, housing area, housing construction.
- **District level, 2015–2021 only:** grain, cotton, vegetable, potato, fodder and fruit areas.
- **Region level only:** gas supplied (table 3728), electricity used (2684, from 2016), cattle, cows, sheep and goats, horses, private cars, household waste, forest fund area.
- **Not published at district level:** livestock numbers. The specification assumes them. The nearest thing is district milk and meat output, which starts in the third quarter of 2026.

Reading it safely:

- The `/sdmx/{id}/table/` JSON stops at regions. Districts appear only in the exports at `/media/uploads/sdmx/sdmx_data_{id}.csv`.
- **Zero often means missing.** District crop areas are `0` for 2010–2014 and 2022–2024 while the region total is not. Dwelling counts turn to `0` from 2019.
- Year columns can be out of order (table 1243 runs 2010, 2011, 2025, 2012). Read by header, never by position.
- Names mix scripts: the Cyrillic name of Arnasoy starts with a Latin "A". Join on SOATO codes, never on names.
- **History changes.** On 12 November 2026 SIAT recalculated every population figure back to 2010 after the January 2026 census. Every download must be kept with its date.

### Cement baseline by CERR for UNDP (2026)

A [plant survey](https://www.undp.org/sites/g/files/zskgke326/files/2026-09/ghg_baseline_cement_eng.pdf) that was not in the starting leads. It gives 2025 output, process CO2, fuel CO2 and electricity CO2 per plant, including four in Jizzakh. Re-checked on 25 December 2026:

| Name in the survey | 2025 cement | Process + fuel CO2 | Status | Who and where |
|---|---|---|---|---|
| Huaxin Jizzakh | 1,940.8 kt | 1,422.6 kt | Kiln | Huaxin Cement Jizzakh LLC, Zafarobod (40.3059, 67.6900) |
| Jizzakh Cement MCJ | 648.0 kt | 496.9 kt | Kiln | **Unknown.** The survey gives only the region. "MCJ" looks like MChJ, "LLC" |
| Jizzakh CP | 192.4 kt | 0 | Grinding only in 2025 | Jizzakh Cement Plant LLC, taxpayer number 309789522, owned by AMMC. Office in Zafarobod, position in Forish (40.3506, 67.5946) |
| Dal Teknik Zomin | 15.0 kt | 11.8 kt | Kiln, petroleum coke | Dashtobod, Zomin district; no coordinates |

- **Correction:** an earlier version of this report gave the 496.9 kt to the AMMC-built plant. The survey says that plant only ground cement in 2025.
- **One name or two plants?** Every "MCJ" value equals a survey default (clinker ratio 0.82, 80 kWh/t, 0.5273 t CO2/t clinker), so the plant sent in no data. The survey's own text names only Huaxin and the Jizzakh Cement Plant in the region. A trade directory, a business directory and the industry association's member list show no such company. It may be a duplicate entry.
- **Corrected 26 December 2026:** it is very probably a real plant. Satellite pictures show a cement works in Forish (40.3843, 67.4390) finished in 2024 and hot at night on 49 dates in 2025. Jalol confirmed the owner the same day: "Jizzax sement" MCHJ. It is in run `baseline-5`. See [document 05](../docs/05-gap-closing-and-procurement.md#22-cement-and-lime).
- **Fuel:** the survey names coal as the main fuel of 22 plants, with Kizilkumcement the only gas-fired one. Heat use confirms it here: Huaxin's fuel CO2 is 103 t per TJ, against 56 for gas and about 96 for coal. So 2025 kiln fuel does not overlap with SIAT gas.
- **Not given:** coordinates, districts, start years, per-plant fuel tonnages or earlier years.
- **Sums that do not add up:** Huaxin's stated total (1,455.8 kt) is 57 kt below its own parts (1,512.9 kt). The regional table gives Jizzakh 2,229.7 kt, but its four plants total 1,999.7 kt.
- **Grid factor:** the survey uses the same 0.569 t/MWh as we do and credits it to the IEA's 2024 edition.

#### What satellites show about the kilns

The Center does not have these dates, so they were read from open imagery on 25 December 2026. The findings are stored in `data/snapshots/cement_kiln_history.csv`.

| Question | Evidence | Answer | Confidence |
|---|---|---|---|
| When did the AMMC kiln stop? | 478 Landsat 8/9 thermal scenes, 2014–2026. The kiln spot is warmer than its surroundings until May or June 2024 and cooler in nearly every scene after that, through 2025. Climate TRACE shows 34% use in 2024 and 4% in 2025 | About June 2024 | High |
| Did it restart? | Warm again in March to May 2026; a dark pile appears at the plant in autumn 2026 | Perhaps, in 2026 | Low |
| When did Huaxin open? | [UzReport](https://uzreport.news/society/jizzaxda-yana-bir-sement-zavodi-ish-boshladi), 1 August 2020; kiln heat from the second half of 2020 | August 2020 | High |
| When did Huaxin switch to coal? | Sentinel-2: a black pile starts to form at the plant in July to September 2021 and is there in most months from February 2022. Regional gas supply fell 116 million m³ in 2022, about what the kiln would have burned | Winter 2021–22 | Medium. The pile shows coal on site, not what was burned |
| Is there another large kiln? | Winter thermal scan of built-up land in the region. It finds Huaxin; none of the other 23 strongest spots looks like a cement plant | None found | Medium. A small or rarely used kiln could be missed |

The AMMC plant shows no lasting coal pile while its kiln ran, so its fuel is taken to be gas.

### eko-nazorat.uz

- Public endpoints cover air quality only: `/api/landing-map/`, `/api/landing-region-stats/` and similar. The page counts 65 devices in Jizzakh; the public map shows 10 of them.
- Values contain a `-9.999` missing marker, and one station that lies in Jizzakh is labelled Navoiy.
- **No Category I or II enterprise list is public.** The rest sits behind a login, which I did not try to pass.
- The [Jizzakh city eco-passport](https://eko-nazorat.uz/yashil-shaharlar/) is useful: 65.2 million kWh in residential buildings, 48,131 t of household waste a year, 27,750 vehicles, 70% sewer connection. Its CO2 field reads "no data".

### National inventory reports

The [2024 inventory in English](https://unfccc.int/sites/default/files/resource/NIR%20Uzb_eng_26_06_2024%20%D1%84%D0%B8%D0%BD%D0%B0%D0%BB.pdf) covers 1990–2021. By 26 December 2026 the site had replaced this file with the newer edition ([record](https://unfccc.int/documents/640099)). Table 3.2.1.3 (p. 36) gives a nationally approved heat content for natural gas, 33.99 TJ per million m³, and uses the IPCC default carbon content, 15.3 tC/TJ. The heat content no longer needs a placeholder.

The newest, [1990–2022 in Russian](https://unfccc.int/sites/default/files/resource/NIR_BTR_kadastrGHG_Uzbekistan_0.pdf), was read in full on 25 December 2026 from a copy Jalol supplied. Page numbers are the printed ones.

- **Warming potentials:** AR5, methane 28 and N2O 265 (p. 31).
- **Clinker:** a national value, 0.5096 t CO2/t (p. 96). It lies below every plant value in the CERR survey (0.5154–0.5463).
- **Forest:** national wood growth per species (p. 187). Juniper works out at 0.15 tC/ha a year, about a fourteenth of the IPCC placeholder used before. Saxaul now has a rate too, 0.22 tC/ha.
- **Livestock, gas and soils:** IPCC defaults, with ranges (pp. 60–61, 153–157, 169).
- **Check:** our factors reproduce its published 2022 livestock methane within 0.1%. Forest growth comes out 2.4% above its net figure, which is after wood removals.
- **Trap:** the "other cattle" column (p. 152) is all cattle. Only after subtracting cows does it give the published emissions.
- **Possible gap:** the country's lime plants mostly use limestone from the Kutermin deposit in Jizzakh. Whether any of them stand in the region is not established.
- **Not in it:** a grid electricity factor, and any district or regional split of emissions.

**Correction, 25 December 2026:** an earlier version of this report cited a "1990–2023 inventory" as Uzbekistan's. That file is the Kyrgyz Republic's. No number was taken from it.

### Resolution 234

Read in full (Cabinet of Ministers, 11 May 2026, in force three months after publication). It governs environmental review, not greenhouse gas reporting.

- **No recurring greenhouse gas form.** The quarterly submission by the 25th (Annex 2, clause 35) covers only how a facility meets the conditions of its review conclusion.
- **Where greenhouse gases do appear:** experts check their amount and carbon-neutrality targets in the review materials (Annex 2, clauses 16b and 28), and the assessment must include reduction or carbon-footprint calculations and a plan (Annex 3, clause 19).
- **What we use:** the application form (Annex 2, Appendix 2) identifies a facility by taxpayer number (STIR), activity code (IFUT), district and mahalla, category and coordinates. `point_sources` holds the same fields. Site and greened areas fit in `external_ids`.

An earlier version of this report repeated a consultancy's reading that suggested quarterly emissions filings. The text does not support it.

Annex 1 works as a checklist of facilities to look for:

| Category | Class (item number) |
|---|---|
| I | Vehicle manufacturing (3), landfills serving over 200,000 people (35), cement (41), farms with over 2,000 cattle or 6,000 sheep and goats (56) |
| II | Asphalt concrete (93), mechanised cement packing (95), fired brick kilns (100) |
| III | Heated greenhouses (141), fuel and gas stations (146), refrigerant and gas refilling (157), lime and gypsum (167) |

### Floraca (land cadastre by district)

[Forest](https://hub.floraca.uz/en/areas/forest/) and [agriculture](https://hub.floraca.uz/en/areas/agriculture/) pages, CC BY 4.0, list state cadastre areas per district.

- **State forest fund:** about 1,555 km² in the region, mostly Forish (715), Zomin (625) and Gallaorol (164).
- **Satellite trees:** about 160 km², mostly Zomin (111) and Bakhmal (42). Bakhmal has only 1 km² of forest fund.
- **What it means:** the forest fund is a legal land category, mostly without dense trees. It cannot stand in for tree cover, and applying forest growth to all of it would overstate removals about tenfold. It is useful as the list of places to ask the Forestry Agency about, above all for saxaul and planted areas.

## Global sources

### Climate TRACE (API 7.3.0, data v5.14.0, 22 December 2026)

- Region search works only as `Jizzax`; the region is `UZB.4_1`.
- The metadata advertises 2015, but plant and district series start in **2021**.
- Area totals already include land-use removals. Zomin 2024 is 731,969 t in total but 842,092 t gross.
- It uses GADM's 12 units, with Jizzakh city merged into "Jizzax District".
- CO2e uses AR6 warming potentials (27.0 for landfill and livestock methane, 273 for N2O).
- Its wastewater model places 551,303 people in Arnasoy, which has 42,500.
- No brick kiln or car plant in Jizzakh appears as a point source.

### Boundaries

HDX's 13 polygons map cleanly to SOATO codes (`UZ08225` is `1708225`) except Yangiobod, whose code is `132766`. The shapes are weaker than the codes: see the contradiction matrix. [Kontur's OpenStreetMap boundaries](https://data.humdata.org/dataset/kontur-boundaries-uzbekistan) match official areas better in Bakhmal, Gallaorol, Forish, Pakhtakor and Mirzachul, but have no polygon for Jizzakh city and carry a share-alike licence.

### Land cover

- The [Esri/Impact Observatory bucket](https://io-10m-annual-lulc.s3.amazonaws.com/) continues to **2025**, two years past the Planetary Computer copy, with no login.
- Tree class in Zomin swings between 4,027 and 9,222 ha from year to year. That is the classifier, not the forest.
- Hansen data finds 71 ha of tree loss in Zomin over 25 years.
- Dynamic World does not fix this. [gee_check.py](gee_check.py) compared the maps over Zomin, 2017–2025 ([output](results/gee_check.json)):

| | Esri | Dynamic World | Hansen |
|---|---|---|---|
| Tree area, lowest to highest year | 4,027 to 9,222 ha | 15,363 to 24,171 ha | not yearly |
| Spread around the mean (standard deviation) | 28% | 14% | not yearly |
| Largest change between two years | 4,730 ha | 8,541 ha | not yearly |
| Tree loss added up, 2017 to 2025 | 13,640 ha | 17,128 ha | 6 ha, canopy above 30% |

- Relative to its larger area Dynamic World is about twice as steady, but it invents more hectares of loss. Even inside the fixed forest mask, where Hansen saw none, it reports 2,480 ha.
- Both maps rise and fall together (correlation 0.91), and Dynamic World follows that year's peak greenness (0.83). That suggests wet and dry years rather than felling, but nine years cannot prove it.
- Only one recipe was tested: the most frequent Dynamic World class from April to October.
- Peak greenness in surface reflectance starts in 2019; Zomin has almost no such scenes earlier. Top-of-atmosphere values go back to 2016 but read about 0.1 lower, so the two must not be joined into one series.

### ODIAC2025

One 1 km cell in Zomin (40.129 N, 68.371 E) holds 37% of the region's January 2022 emissions. The cells around the Huaxin kiln peak at 25 t. The likeliest cause is a misplaced point source, which I have not confirmed.

### EDGAR 2026

Every EDGAR address redirects to a notice that says the service is unavailable until 3 January inclusive. Nothing in these reports relies on EDGAR.

## Open-source tools

| Tool | Licence | Verdict |
|---|---|---|
| h3-py, exactextract, pystac-client | Apache 2.0 | Use |
| Martin, TiPg | MIT | Use Martin |
| MapLibre GL JS | Permissive, own notice | Use |
| CityCatalyst | AGPL 3.0 | Read for ideas, copy no code |
| climate-trace-tools | CC BY 4.0 | Skip, call the API directly |
| ghgpy | **Non-commercial licence** | Do not use: it conflicts with an open-source release |
