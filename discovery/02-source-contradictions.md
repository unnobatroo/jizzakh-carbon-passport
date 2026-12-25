# Source contradiction matrix

Each row is a disagreement found in live data. "Rule" is what I recommend the project does about it.

## Industry

| Question | Source A | Source B | Rule |
|---|---|---|---|
| **Which district holds Huaxin?** | HDX and GADM: Zafarobod. The plant's [impact assessment](https://ewsdata.rightsindevelopment.org/files/documents/80/IFC-42380.pdf) also says Zafarobod | OpenStreetMap: Forish, 230 m outside Zafarobod | Zafarobod, the site address, until a cadastre polygon settles it |
| **Which district holds AMMC Jizzakh Cement?** | Specification and registered office: Zafarobod | HDX, OpenStreetMap and GADM: Forish. It is 1.8 km from Zafarobod on HDX | **Ask the partner.** Forish until confirmed |
| **2025 kiln emissions, both plants** | CERR/UNDP survey: 1,919,500 t process and fuel | Climate TRACE: 567,905 t | Survey for 2025. Climate TRACE is 3.4 times lower |
| AMMC, 2025 | Survey: grinding only, no kiln CO2 | Climate TRACE: 33,788 t CO2, with zero in six months | Survey. Both point to a stopped kiln |
| **Who emitted 496,900 t in 2025?** | Survey: "Jizzakh Cement MCJ", 648,000 t cement, a kiln | No directory lists the company, and satellite heat shows no other large kiln | Left out and listed. Probably a duplicate entry, not proven |
| "Nearly 1 Mt a year combined" | Specification | 0.91 Mt (Climate TRACE 2024); 1.69 Mt (Climate TRACE 2021); 1.92 Mt (survey 2025) | Drop the phrase |
| Huaxin capacity | GEM: 1.66 Mt cement, 2.00 Mt clinker | Survey: 2.00 Mt cement capacity, 1.94 Mt made | GEM's two figures look swapped. Use the survey |
| AMMC capacity | GEM: 1.35 Mt | Survey: 1.00 Mt of grinding | Ask the plant |
| Huaxin parts and total | Process, fuel and power add up to 1,512.9 kt | Same table states 1,455.8 kt | Ask CERR; carry the 4% gap as uncertainty |
| Regional cement total, 2024 | Climate TRACE by plant: 908,560 t | Climate TRACE by area: 937,209 t | Point sources only; never add the remainder |

A possible explanation for the first two rows: official statistics give Zafarobod 520 km², but both boundary sets draw it at 430–440 km². The missing strip may be where the kilns stand. Cadastre polygons would settle it.

## Places

| Question | Source A | Source B | Rule |
|---|---|---|---|
| Number of units | SIAT, HDX: 13 | GADM (Climate TRACE): 12, city merged with Sharof Rashidov. OpenStreetMap: 12, city left as a hole | 13, keyed by SOATO |
| Same name, different place | "Sharof Rashidov" in Jizzakh | "Sharof Rashidov" in Sirdaryo (GADM) | Never join on names |
| Jizzakh city | SIAT and the city passport: 100 km², 209,200 people | HDX polygon: 31 km², with 25,022 people inside it | HDX's city shape is unusable. Request the cadastre polygon |
| Bakhmal | SIAT: 1,860 km². OpenStreetMap: 1,850 | HDX: 1,505 km² | OpenStreetMap shape as a check, cadastre as the fix |
| Forish | SIAT: 9,540 km². OpenStreetMap: 9,476 | HDX: 10,113 km² | Same |
| Zomin and Zarbdor area | SIAT 2024 and 2025: 2,870 and 510 km² | SIAT 2023 and 2026: about 2,670 and 710 km² | A transfer of about 200 km². [Reported in May 2017](https://jch.kun.uz/news/2017/05/29/zomin-va-zarbdor-tumanlari-cegaralari-uzgartirilmokda) (headline only read) |
| Spelling | Zomin, Mirzachul, Gallaorol | HDX: Zaamin, Paxtakor, Gallyaaral, Farish, Dzhizak | See [crosswalk.csv](results/crosswalk.csv) |

## Statistics

| Question | Source A | Source B | Rule |
|---|---|---|---|
| Region population, 2025 | SIAT before the census revision: 1,537,600 | SIAT now: 1,493,500 | Store both with dates, use the newest |
| Zafarobod population, 2025 | Before: 54,500 | Now: 50,000 (−8%) | Same |
| Zomin and Zarbdor, 2017 to 2018 | Zomin: 165,100 to 154,300 | Zarbdor: 59,200 to 74,200 | Boundary transfer. Reconstruct the pair together, then split |
| Cattle, 2024 to 2025 | 964,400 | 801,900 (−17%), while cows rise 6% | Probably the agricultural census. Treat as a series break until SIAT confirms |
| Arnasoy population | SIAT 2024: 42,500 | Climate TRACE wastewater: 551,303 | Reject Climate TRACE wastewater by district |
| Jizzakh city waste | Generated: 48,131 t a year | Sorted for recycling in 2023: 72,628 t | The second cannot be city waste alone. Use the first |

## Energy

| Question | Source A | Source B | Rule |
|---|---|---|---|
| Fuel burnt in buildings, 2025 | Climate TRACE: 1.55 Mt CO2e | All gas from the regional distributor: 755.5 million m³, or 1.44 Mt CO2 | Buildings alone cannot exceed all distributed gas unless coal and LPG fill the gap. Calibrate to SIAT |
| Kiln fuel | Survey: 846,400 t CO2, equal to 444 million m³ if it is all gas | Would be 59% of all distributed gas | Kilns may buy gas outside the distributor. Ask before subtracting |
| Gas heat content | National inventory: 33.99 TJ per million m³ | CERR report: 36.0 | National inventory |
| Grid factor | CERR report: 0.569 t/MWh, credited to the IEA's 2024 edition | [UN standard baseline of 2013](https://cdm.unfccc.int/sunsetcms/storage/contents/stored-file-20150727172951410/Standardized%20Baseline_PSB005_ver01.0.pdf): 0.569 operating margin, expired 2016 | The match suggests an old number reused. **Placeholder** until the Center gives an annual factor |

## Science conventions

| Question | Source A | Source B | Rule |
|---|---|---|---|
| Warming potentials | Inventory 1990–2021: AR4 (methane 25, N2O 298) | Inventory 1990–2022: AR5. Climate TRACE: AR6 | Store tonnes of each gas; convert with AR5 (28, 265) at the end |
| Clinker factor | National inventory: 0.5096 | CERR's plant range: 0.5154–0.5463, default 0.5273 | Plant value where known, otherwise the national one with a 7% range |
| Zomin tree area | WorldCover: 13,403 ha (2020), 19,473 ha (2021) | Esri: 8,323 and 4,253 ha. Hansen, canopy above 30% in 2000: 14,437 ha | No annual map is a forest inventory. See the plan |
| Zomin tree loss | Esri, 2020 to 2021: 4,126 ha | Hansen, 2001–2025: 71 ha | Hansen for loss |
| Forest area | State forest fund, region: 275,200 ha (2023) | Mapped tree cover is a small fraction of that | Legal forest land is not tree cover |
| Hexagon size at this latitude | Specification: 5.16 and 0.74 km² (global averages) | Measured here: 6.12 and 0.87 km² | Compute each cell's area |
