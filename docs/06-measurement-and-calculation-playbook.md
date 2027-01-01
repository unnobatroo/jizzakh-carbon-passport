# Measuring and calculating: sector by sector

Companion to [document 05](05-gap-closing-and-procurement.md). It says what to measure in Jizzakh, how to calculate it, how to check it and how to store it. Written 26 December 2026. Nothing here has been run on the live data.

**About the equations.** They follow the IPCC 2006 Guidelines and the 2019 Refinement, with their numbers in brackets. Equations marked † were compared with the text of the guidelines during this work. The others are standard but were typed from knowledge; compare them with the PDF before coding.

**Constants.** GWP from AR5: CH4 28, N2O 265. CO2 per carbon: 44/12. N2O per N2O-N: 44/28. Methane energy: 55.65 MJ/kg.

**Data tiers.** Two scales share the word "tier":

| | IPCC tier (method) | This project's `data_tier` (evidence) |
|---|---|---|
| 1 | Default factor | Regional or global figure shared out |
| 2 | National or measured factor | Metered total or remote sensing |
| 3 | Plant data or a detailed model | Verified plant report |

## 1. Livestock: 2,254 kt

**Contents today:** enteric methane 1,528, manure 232, manure on soils 495.

### Method

- **Tier 1, in use:** heads × factor (10.19)†. Cows 61 kg CH4 a year, other cattle 47, sheep and goats 5, horses 18.
- **Tier 2, the target for cattle and sheep.** Work out feed energy from the animal, then methane from feed.

```
NE_m  = Cf_i × W^0.75                                        maintenance (10.3)†
NE_a  = C_a × NE_m                                           activity (10.4)†
NE_g  = 22.02 × (W / (C × MW))^0.75 × WG^1.097               growth (10.6)
NE_l  = milk × (1.47 + 0.40 × fat%)                          milk (10.8)
NE_p  = C_preg × NE_m                                        pregnancy (10.13)†
REM   = 1.123 − 4.092e-3 × DE + 1.126e-5 × DE² − 25.4 / DE   (10.14)†
REG   = 1.164 − 5.160e-3 × DE + 1.308e-5 × DE² − 37.4 / DE   (10.15)†
GE    = [ (NE_m + NE_a + NE_l + NE_work + NE_p) / REM + NE_g / REG ] / (DE / 100)   (10.16)†
EF    = GE × (Ym / 100) × 365 / 55.65                        kg CH4 per head (10.21)†
```

- `W` live weight, kg. `MW` mature weight. `WG` gain, kg/day. `milk` kg/day averaged over 365 days. `DE` digestible energy, % of feed energy.
- `Ym`: 6.5% ± 1.0 for cattle in 2006 (Table 10.12)†. The 2019 edition keeps 6.5% for cows below 5,000 kg of milk a year.
- **Manure methane** (10.23, 10.24): `VS = [GE × (1 − DE/100) + UE × GE] × (1 − ASH) / 18.45`, then `EF = VS × 365 × Bo × 0.67 × Σ(MCF/100 × MS)`.
- **Manure N2O** (10.25): `N2O = heads × Nex × MS × EF3 × 44/28`, plus indirect losses. Manure on pasture goes to soils, never to both.
- **Tier 3:** breath or chamber measurements at a research farm. A national job, not a regional one.

### What matters most

Test calculation for an *illustrative* cow: 400 kg, 7 kg milk a day, DE 60%, some grazing. These are not survey values. Result: 92 kg CH4 a year.

| Change | Result, kg | Effect |
|---|---:|---:|
| Ym 5.5 to 7.5% | 78 to 106 | ±15% |
| DE 65 to 55% | 82 to 106 | −11 to +15% |
| Weight ±20% | 83 to 101 | ±10% |
| Milk ±20% | 86 to 98 | ±7% |
| Milk fat 3.4 to 4.2% | 90 to 94 | ±2% |

The current factor for cows is 61 kg. If real cows are close to this example, emissions from cows would rise by half. That is a reason to measure, not a result.

### Field protocol

| Measure | How | Sample | When |
|---|---|---|---|
| Live weight | Chest tape, checked on a scale for every tenth animal | 100 to 140 per group (cows, young cattle, bulls, ewes) for ±5% | Spring and autumn |
| Milk | Weigh one full day | 60 cows | Four times a year |
| Feed quality | Collect the daily ration; laboratory for DE, protein, ash | 30 mixed samples for each season | Winter and summer |
| Manure | Ask and look: dry heap, pit, pasture, burned as fuel | All 240 households | Once |
| Herd make-up | Age and sex count | All 240 households | Twice |

Sample size: `n = (1.96 × CV / E)²`. With 25% spread and 5% error that is 97. Multiply by 1.5 to 2 because animals in one village are alike.

**Districts:** Bakhmal and Gallaorol (mountain and rain-fed), Sharof Rashidov (near the city), Mirzachul (irrigated).

**Checks:** GE should be 2 to 3% of body weight as dry feed (GE ÷ 18.45). Milk sold must not exceed heads × milk. Register heads must match statistics within 10%, or the reason is written down.

### The 2025 break

The 2025 farm census cut regional cattle by about 17%. This is a change in counting, not a loss of animals.

1. Mark 2025 with `is_series_break = true`.
2. Get both counts for the same date from the Statistics Agency. Ratio `R = census / old count`.
3. Multiply earlier years by `R` (section 7). If the error grew since the last census, spread the correction evenly from that census to 2025.
4. Until both counts exist, leave the break visible. Do not smooth it.

**National register:** [compulsory animal registration](https://kun.uz/en/news/2025/08/07/uzbekistan-to-launch-nationwide-animal-identification-database) started in August 2026. Coverage is still partial: [360,000 of 1 million cattle](https://tafs.uz/en/2026/12/24/360-000-of-1-million-cattle-in-tashkent-region-entered-into-identification-system) in Tashkent region by December 2026. Use it for age and breed now, and for totals once it passes 90%.

**Storage:** new rows in `emission_factors` with `valid_from`, source and range. `data_tier = 1` while district heads are shared out, 2 when they come from the register.

## 2. Cement, lime, glass and brick: 1,423 kt, plus missing plants

### Cement

```
Tier 1:  CO2 = [Σ(cement × clinker share) − clinker imports + exports] × EF              (2.1)†
Tier 2:  CO2 = M_clinker × EF_clinker × CF_ckd                                            (2.2)†
         EF_clinker = 0.785 × (CaO − CaO_non-carbonate) + 1.092 × (MgO − MgO_non-carbonate)
         default 0.51 × 1.02 = 0.52                                                       (2.4)†
         CF_ckd = 1 + (M_d / M_cl) × C_d × F_d × (EF_c / EF_cl)                           (2.5)†
Tier 3:  CO2 = Σ(EF_i × M_i × F_i) − M_d × C_d × (1 − F_d) × EF_d + Σ(M_k × X_k × EF_k)   (2.3)†
Fuel:    CO2 = Σ fuel_t × NCV × EF_CO2 × oxidation
```

- 0.785 and 1.092 are 44/56 and 44/40, the CO2 released per tonne of CaO and MgO.
- In (2.3): `M_i` carbonate used, `F_i` share calcined, `M_d` dust not returned, `C_d` its original carbonate share, `F_d` its calcined share, `M_k` and `X_k` other raw material with carbon.
- **Clinker, never cement.** A plant that only grinds, like the AMMC-built one since mid-2024, has no process CO2.

| Measure | How often | IPCC range† |
|---|---|---|
| Clinker weight | Daily, belt scale; tied to stock every month | 1–2% |
| Clinker CaO and MgO | Daily X-ray analysis, monthly mean | 1–2% |
| CaO not from carbonate (slag, ash) | Monthly | 1–3% if ignored |
| Dust not returned | Weighed when removed | 5–10% |
| Coal heat value | Each delivery or weekly mixed sample, bomb calorimeter (ISO 1928) | 1–3% [judgement] |
| Coal carbon and moisture | Monthly | |
| Gas volume | Custody meter; heat value from the supplier's certificate | 1–2% [judgement] |

**Mass balance or stack monitor?** Use the mass balance. In a [US rule consultation](https://www.epa.gov/sites/default/files/2015-02/documents/subparth-cementproduction2.pdf) a cement company put stack monitors at about ±7.5% and said the clinker method does better. That is the industry's own claim, but IPCC's ranges point the same way. A monitor also measures fuel and process CO2 together, and it needs a flow meter in a dusty stack. Require one only if carbon trading rules do.

**Checks**

1. Process CO2 between 0.50 and 0.55 t per tonne of clinker.
2. Heat 3.0 to 4.5 GJ per tonne of clinker for a dry kiln.
3. Clinker + additions − stock change = cement made, within 3%.
4. Cement sold on tax invoices and on UzEx agrees within 5%, after stocks.
5. Kiln days in the plant log match hot nights in VIIRS and Landsat.

**Forish plant until a report arrives:** book the survey's 280.2 kt process and 216.7 kt fuel, `data_tier = 1`, `series_method = uncalibrated_proxy`, commissioning year 2024, zero before. Suggested range ±25%, because all its values are defaults. Its 2025 capacity is stated as 2,000 kt and output as 648 kt.

### Lime

`CO2 = Σ(EF_lime × M_lime × CF_lkd × C_h)` (2.6)†. Default 0.75 t CO2 per tonne of quicklime (2.8)†. For hydrated lime use 0.97 (`C_h`)†. Better: `EF = 0.785 × CaO share` (2.9)†, minus carbonate left after firing. Measure tonnes sold, CaO and loss on ignition monthly, and fuel. Shaft kilns under-fire, so take five samples from each batch.

**Check:** limestone dug × 0.44 is the most process CO2 a quarry can give. Mineral tax returns hold the tonnes.

### Glass

`CO2 = M_glass × 0.20 × (1 − cullet share)` (2.10)†. Tier 3 uses the carbonates bought: soda ash 0.415 t CO2 per tonne, limestone 0.440, dolomite 0.477. Purchase invoices are enough. Ask MingYuan for tonnes melted, not sheets sold.

### Brick kilns

Nobody reports these, so count them.

```
bricks = kilns × firings a year × bricks per firing × share fired well
fuel   = bricks × fuel per 1,000 bricks          (weighed at 5 kilns)
CO2    = fuel × NCV × EF  +  clay × carbonate share × 0.440
```

1. **Find kilns:** OpenStreetMap, then 50 cm pictures of known areas. Two people mark them separately. If they find `a` and `b` kilns and agree on `m`, the total is about `a × b / m`.
2. **Count firings:** Landsat heat works for large tunnel kilns. For small clamps use fresh ash and stack changes in Sentinel-2, twice a month from April to October.
3. **Visit five to eight kilns** for a full firing: weigh coal, count bricks, take three clay and three coal samples.
4. **Cross-check** with clay tonnes in mineral tax returns.

Expected range: ±40% in the first year.

**Storage for all plants:** `point_sources` for each site. If the figure is unknown, no row with zero: use `missing_reason`. Process and fuel stay in separate rows.

## 3. Homes, offices and heating: gas 1,445 kt, bottled gas 65 kt, electricity 1,265 kt

```
CO2 = gas_m3 × NCV × EF × oxidation
District gas:   billed by district and tariff class
Balance:        gas in at stations = billed + own use + unmetered use + leaks ± meter error
Electricity:    Scope 2 = kWh used × grid factor of that year
Grid factor:    Σ(fuel × NCV × EF) / net generation      heat plants: split fuel between power and heat
```

- **Tier 1, now:** regional gas shared by population, ±30% per district.
- **Tier 2:** monthly meter totals. **Tier 3:** plant and boiler-house meters.
- **Heating plants:** each boiler house is a point source once its gas is known. Subtract it from the district total.
- **Meter correction:** `district use = metered total / share of meters reporting`, only if at least 90% report and the silent ones are similar. Below 90%, keep the district as `data_tier = 1`.
- **Gas quality:** ask for the monthly certificate. Methane share and heat value move CO2 per m³ by 1 to 3%.
- **Winter coal and wood:** ask 240 households (the livestock survey visits) how many tonnes they bought. Test ten coal samples for heat value. Biomass CO2 is a memo item; its CH4 and N2O count.

**Checks:** gas per person and per heating degree-day should be similar in like districts. A jump above 20% between years needs a reason. District sums must equal the regional statistic within 3%.

## 4. Gas leaks

**Today:** 1.8 t CH4 per million m³, 38 kt CO2e, range up to +500%. State figures give 7.6% losses, most of which may be theft and meter error.

1. **Balance first.** One district with good meters: gas in, gas billed, theft found, own use. The rest is the highest possible leak.
2. **Drive.** Methane analyser with GPS, inlet at bumper height, 20 to 30 km/h, light wind, each street twice on different days. Two weeks cover the city. Ethane separates pipe gas from dumps and sewers.
3. **Turn peaks into rates** with a published calibration, tested on the spot with a bottle releasing a known flow. Without that test, only rank leaks.
4. **Bag or chamber** 30 leaks, including 10 at regulators and meters, for the true mean. A few leaks hold most of the gas, so sample the biggest ones on purpose and weight the rest.
5. **Scale up:** `CH4 = Σ(km of pipe × leaks per km × mean rate) + Σ(regulators × rate) + Σ(meters × rate)`, by pipe material and age.

**Compressor station:** ask the operator for vented gas, seal type, starts and stops. Inspect with a leak camera. Two plumes show it can leak, not how much it leaks a year. For a satellite average, include the days with no plume: `mean = Σ rates / all valid passes`, and give the detection limit.

**Storage:** distribution leaks are `AREA`; the station is a point source. Expected range ±40%.

## 5. Road transport: 646 kt

```
Region:    CO2 = Σ fuel sold × density × NCV × EF             (Tier 1 and 2)
Vehicles:  CO2 = Σ cars_k × km_k × fuel_per_km_k × NCV × EF_k (Tier 2, a check and a split)
CH4, N2O:  Σ km_k,technology × EF                             (Tier 3, COPERT classes)
```

1. **Total from fuel sold**, once the Tax Committee table exists. This ends the 2023 freeze.
2. **Compressed gas:** take station sales by product code and subtract them from gas that SIAT already counts. This removes the overlap of about 340 kt.
3. **Split between districts by traffic, not by station.** Count at 15 to 20 points, seven days, in spring and autumn. Phone video and open-source counting are enough. Record plates only as class totals.
4. **Kilometres per car:** odometer at the yearly inspection, two readings a year apart. Ask the traffic police for class means by district, no plates. 200 taxis and 200 private cars give about ±10% if direct data is refused.
5. **Through traffic:** a two-day roadside survey at three points on the M39. Under the territorial rule, all driving inside the region counts, wherever the fuel was bought. Show the fuel-sold figure and the difference.

**Checks:** `fuel sold ÷ (cars × km)` should be 6 to 12 litres per 100 km for cars. The region had 147,744 privately owned vehicles on 1 October 2026 ([Statistics Agency, through Spot](https://www.spot.uz/ru/2026/12/26/cars-ownership)).

**Splicing:** if 2024 to 2026 fuel sales arrive and 2023 is also available, use 2023 as the overlap year. Expected range: region ±7%, districts ±20%.

## 6. Waste and waste water: 309 kt

### Dumps, 107 kt

First-order decay (Volume 5, 3.1 to 3.6):

```
DDOCm_deposited = W × DOC × DOCf × MCF
DDOCma_T   = DDOCmd_T + DDOCma_(T−1) × e^(−k)
decomposed = DDOCma_(T−1) × (1 − e^(−k))
CH4        = (decomposed × F × 16/12 − recovered) × (1 − OX)
```

Defaults: `DOCf` 0.5, `F` 0.5, `OX` 0 (0.1 only for well-covered sites). `MCF` 0.4 for shallow unmanaged, 0.8 for deep or wet, 1.0 for managed. Dry climate `k` is about 0.05 for mixed waste.

| Measure | How | When |
|---|---|---|
| Tonnes | Weighbridge. Without one, weigh 50 trucks of each type and count trips | One week per season |
| Make-up | Sort 100 kg samples, 10 per site and season | Winter and summer |
| Depth and cover | Site visit, drone height model | Once a year |
| Burning | Visits, VIIRS | All year |
| Old waste | Population × waste per person since 1970 | Once |

**Checks:** 0.3 to 1.0 kg per person a day. Compare with collection billing. Burned waste must be taken out of the decay model.

### Waste water, 202 kt

```
TOW = people × BOD × 0.001 × 365
CH4 = Σ (share_system × Bo × MCF_system) × (TOW − sludge) − recovered      Bo = 0.6 kg CH4 per kg BOD
N2O = people × protein × 0.16 × factors × EF × 44/28
```

The key unknown is how homes dispose of water. Ask O'zsuvta'minot for connected homes by district, and the inventory's authors for the pit type they assume. A dry pit has MCF near 0.1; a wet or shared one can be 0.5 to 0.7. The household survey (240 visits) should record pit type, water table and emptying. At the treatment plant, measure oxygen demand in and out every month.

With the city about 70% sewered and most villages on pits, a single regional share must not be spread evenly. Expected range ±45%.

## 7. Land use: −102 kt

```
Trees that stay:  ΔC = area × G × 44/12, only up to maturity       (gain, stored negative)
Trees lost:       CO2 = area × (stock_before − stock_after) × 44/12
Annual crops:     0
```

**Field plots.** 40 plots in juniper (Zomin 28, Bakhmal 12), 30 × 30 m, placed at random in three canopy classes from the CTrees map.

- For each tree above 5 cm: diameter at 1.3 m. Junipers often have several stems below that height, so also measure at 0.3 m and combine stems as `D = √Σd²`. Height, and crown in two directions.
- Wood density from 30 cores. Two cores per plot for yearly growth.
- `biomass = density × volume × expansion`, or `B = a × (ρ D² H)^b` fitted from 15 to 20 trees. Felling is not allowed in the reserve, so use fallen trees, or trunk volume from photographs. No published equation for the local juniper was found in this search. State the borrowed equation and test it.
- **LiDAR** over 500 to 1,000 ha including all plots. Fit `biomass = f(mean height, cover)`, keep ten plots aside for testing, then scale to the satellite map.

Target: stock ±15%. For growth, a repeat visit after five years beats any single survey.

**Orchards.** 60 orchards by species and planting year: diameter, height, spacing, pruned wood. Growth is biomass ÷ age. Growth stops at maturity, and a cleared orchard is a loss in that year. Ask for planting and clearing areas from the agriculture department each year.

**Saxaul and shrubs.** 40 plots of 10 × 10 m with crown and height; weigh 20 whole shrubs. Map from Sentinel-2 with at least 200 checked points. No removals until the map reaches 80% accuracy for that class.

**Aidar-Arnasay.** Changing water is not a sink. Reeds are a yearly cycle, near zero. Flooded land emits methane; keep it listed as excluded until chamber data exist.

**Never:** green area as removals, single-year satellite tree maps as loss, soil maps as yearly change.

## 8. Farm soils: 550 kt with manure

```
N2O direct = (N_fertiliser + N_manure + N_residues) × EF1 × 44/28
```

`EF1` is 0.010 in the national inventory. The 2019 edition gives 0.005 for dry climates and 0.016 for synthetic fertiliser in wet ones. It sorts by rain, so Jizzakh is dry on paper, but irrigated fields may behave like wet ones. Fertiliser alone ranges from 34 to 80 kt between the two. Measure on six fields (cotton and wheat; drip, furrow and unfertilised), chambers twice a week for three weeks after each fertilising or irrigation, then every two weeks. One national campaign serves every irrigated region.

## 9. Joining old and new data

| Situation | Method (2019 Refinement, Volume 1, Chapter 5) | In the code |
|---|---|---|
| Old and new both exist for one or more years | **Overlap:** `y_t = x_t × mean(y_i / x_i)` over the shared years | `overlap_splice` |
| No shared year, but a driver is known | **Surrogate:** `y_t = y_0 × s_t / s_0` | `surrogate_backcast` |
| A year is missing in the middle | **Interpolate**, marked | not built |
| Plant opened or closed | Zero outside its life, never spliced | `point_source_series` |

**Rules**

1. Use three shared years or more when possible. If the yearly ratios differ by more than 15%, the two sources measure different things. Find out why before joining.
2. Splice activity data (heads, m³, litres), not CO2, where both exist.
3. A changed factor is not a break. Recalculate every year with it.
4. A real event is not a break. New solar plants lower the 2024 factor; the series must show it.
5. Joined years keep `data_tier = 1` and take `series_method = spliced_overlap`. New data do not make old years measured.
6. Uncertainty of a joined year: `√(U_old² + U_ratio²)`.

**Example, grid factor.** Climate TRACE over Ember averages 0.568 for 2021 to 2023, against 0.569 in use. The ratio is 1.00, so 2024 and 2025 join without a step.

## 10. Uncertainty

```
Multiplying:   U = √(U_activity² + U_factor² + U_share²)
Adding:        U = √Σ(U_i × x_i)² / |Σ x_i|
```

- Shared factors are correlated. The cow factor is the same in 13 districts, so add its error directly, then combine with other sectors.
- A plant's rows of one year share its output. That part of their ranges (`output_low_pct`, `output_high_pct`) adds directly within the plant; different plants are independent in it.
- The share error cancels in the regional sum, because the parts add up to a known total. It counts only for districts.
- Soils and leaks are lopsided. Keep the low and high side apart, or run 10,000 random draws with a lognormal shape.

**What drives the 2025 regional range** (half-widths, kt, run `baseline-7`):

| Source | Low side | High side |
|---|---:|---:|
| Manure on soils | 422 | 1,022 |
| Enteric methane | 465 | 465 |
| Road | 233 | 233 |
| Gas leaks | 8 | 190 |
| Electricity (Scope 2) | 166 | 166 |
| Cement, process and fuel | 144 and 133 | 144 and 133 |
| Manure storage | 88 | 131 |
| Fertiliser | 44 | 119 |
| Network gas | 102 | 102 |
| Waste water | 89 | 89 |

The table treats the gases of a source as independent and the animals or plants within a row as fully linked. This is a simpler rule than the live model uses, so rows will not add up to its published range. The ranking is what counts: livestock first.

## 11. Checks before any new run

1. Region Scope 1 equals the sum of districts, point sources included.
2. Every plant is zero before its opening year.
3. Regional gas: districts + plants + heating = the statistic, within 3%.
4. Cement fuel is not also in regional gas or coal.
5. Compressed gas appears once.
6. Scope 2 never enters Scope 1 or the net figure.
7. No year moves by more than 10% without a written reason.
8. Compare with Climate TRACE, and with EDGAR when it returns. Explain gaps above 30%. Never adjust to match them.
9. A second person repeats one district from raw files to the final number.

## 12. Where it goes in the database

All 13 tables stay as they are.

| Step | Table | What to write |
|---|---|---|
| Save the file as received | `source_snapshots` | `source_key`, `url`, `retrieved_at`, `sha256`, `licence`, `storage_path`. For a letter, use the letter number as key |
| New borders | `spatial_unit_versions`, `spatial_fragments`, `admin_crosswalk` | New `boundary_set` with a start date; never replace the old shape |
| New plant | `point_sources` | Position, `assignment_basis`, `reporting_district_id`, `legal_district_id`, `stir`, `eia_category`, `commissioning_year`, `capacity_timeline` |
| New factor | `emission_factors` | New `version`, `valid_from`, low and high range, `source_ref`, `is_placeholder_default`. Never edit the old row |
| New GWP set | `gwp_values` | Only with a new edition |
| New calculation | `inventory_runs` | New `version_tag`, notes, `is_published = false` until reviewed |
| Results | `activity_observations` | Activity, mass by gas, `data_tier`, `series_method`, `is_series_break`, three uncertainty fields, `snapshot_id` |
| Not known | `activity_observations` | Empty values and a `missing_reason` |
| Head counts, people | `unit_indicators` | With date and snapshot |
| Land | `land_cover_metrics` | `loss_evidence` is required for any loss |
| Passport | `carbon_passports` | Written once per run |

**Gaps in the present schema:** one snapshot per observation, so a figure from two files names the second in `source_ref`. Plant reports have no table for verifier or status. Add these only when the ministry's form is known.

### Suggested runs

| Run | Contents | `is_series_break` |
|---|---|---|
| A, done as `baseline-5` | Forish plant, Dal Teknik, grid factor for 2024 and 2025, forest stock. `baseline-6` stops counting cleared forest as growing (0.1 kt a year) and corrects the ranges of soil N2O, land use, 2015 electricity and the AMMC-built plant before 2025. `baseline-7` corrects the ranges of cement before 2025 and of manure on soils, and changes no figure | none |
| B | Tax Committee fuel, compressed gas overlap removed | 2024, if no shared year |
| C | Meter totals by district | first metered year |
| D | Livestock Tier 2 and joined head counts | 2025 break closed |
| E | Plant reports under O'RQ-1073 | none; plants are single series |

Each run stays unpublished until its before-and-after table is approved.
