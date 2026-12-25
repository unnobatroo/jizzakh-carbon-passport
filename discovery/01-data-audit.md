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
| Dynamic World | **Needs a Google Earth Engine account** | not tested | not tested | Test once an account exists |
| Global Forest Watch net flux | **Pixel data needs an API key** | not tested | 25-year total | Optional |
| Open Data Portal API | **Needs an access token** | not tested | not tested | Low priority |
| Resolution 234 official text | **Blocked (403)** | not applicable | not applicable | Read through a consultancy summary only |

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

A [plant survey](https://www.undp.org/sites/g/files/zskgke326/files/2026-09/ghg_baseline_cement_eng.pdf) that was not in the starting leads. It gives 2025 output, process CO2, fuel CO2 and electricity CO2 per plant, including four in Jizzakh: Huaxin, Jizzakh Cement (the AMMC-built kiln), Jizzakh CP (grinding only) and Dal Teknik Zomin.

### eko-nazorat.uz

- Public endpoints cover air quality only: `/api/landing-map/`, `/api/landing-region-stats/` and similar. The page counts 65 devices in Jizzakh; the public map shows 10 of them.
- Values contain a `-9.999` missing marker, and one station that lies in Jizzakh is labelled Navoiy.
- **No Category I or II enterprise list is public.** The rest sits behind a login, which I did not try to pass.
- The [Jizzakh city eco-passport](https://eko-nazorat.uz/yashil-shaharlar/) is useful: 65.2 million kWh in residential buildings, 48,131 t of household waste a year, 27,750 vehicles, 70% sewer connection. Its CO2 field reads "no data".

### National inventory reports

The [2024 inventory in English](https://unfccc.int/sites/default/files/resource/NIR%20Uzb_eng_26_06_2024%20%D1%84%D0%B8%D0%BD%D0%B0%D0%BB.pdf) covers 1990–2021. Table 3.2.1.3 (p. 36) gives a nationally approved heat content for natural gas, 33.99 TJ per million m³, and uses the IPCC default carbon content, 15.3 tC/TJ. The heat content no longer needs a placeholder.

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

[HPBS's summary](https://hpbs.uz/en/articles/greenhouse-gas-reporting-uzbekistan-resolution-234/) says it took effect on 14 August 2026, puts cement plants in Category I, and requires a quarterly submission by the 25th of the following month. It describes that submission as evidence of compliance with the environmental review conclusion. Whether a facility must file a full emissions inventory each quarter is **not established**, and the official text needs a legal read before we rely on it.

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
