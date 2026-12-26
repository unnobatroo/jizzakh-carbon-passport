"""Build one unpublished inventory run for all 13 districts: `python -m etl.run [--refresh] [--tag NAME]`.

Regional totals are official where they exist. Districts get a share of them, and every shared row says how.
Sectors without a usable figure are written as missing, with the reason, so no passport looks complete when it is not.
"""

import argparse
import csv
import io
import os
from collections.abc import Callable, Iterable, Mapping
from dataclasses import dataclass, field
from datetime import UTC, datetime

import psycopg

from etl import boundaries, cement, greenness, land_cover, siat, snapshots
from etl.calc_engine import (
    C_TO_CO2,
    N2O_N_TO_N2O,
    Estimate,
    allocate,
    annual_cropland_flux_tco2,
    combine_pct,
    forest_flux_tco2,
    net_range_pct,
    orchard_flux_tco2,
    surrogate_backcast,
)
from etl.seed import DEFAULT_DATABASE_URL, load_factors, seed

YEARS = range(2015, 2026)
NATIONAL_FILE = "national_inventory.csv"
CATTLE_BREAK = 2025  # the regional herd falls 17% in one year; cause unconfirmed

METHODOLOGY = """Status: unpublished baseline, AR5 warming potentials, HDX boundaries as of 2026 for every year.

Regional statistics: gas, LPG, electricity, herds and crop areas come from SIAT.

Scaled from the country: road transport, landfills, wastewater and fertiliser come from the national inventory 1990-2022,
scaled to Jizzakh, with 2022 rates held for 2023-2025.

Cement: plant survey for 2025, earlier years from satellite evidence. Kiln gas is subtracted from SIAT's total in every year a
kiln burned gas. Jizzax sement in Forish opened in August 2024; 2024 is scaled by its hot nights in satellite data (12 against 49 in
2025). The survey filled its figures and Dal Teknik's with default rates. Dal Teknik has no figure before 2025.

Electricity: 0.569 t CO2 per MWh to 2023, then CO2 of the country's power plants (Climate TRACE) over generation (Ember): 0.494 in
2024 and 0.456 in 2025. Placeholder until an official yearly factor. Ember's own intensity is life cycle and is not used.

Forest stock: 20.7 tC per hectare, from the national inventory's 29 m3 of wood per hectare. Its Table 6.10 gives 71.4, which two
satellite biomass maps contradict (18 to 30).

District values: shares of regional totals. Ranges marked 'judgement' in the sources are the compiler's own.

Possible double count: the national inventory puts 53% of 2022 road emissions down to compressed natural gas (its Table A.3.1 and
key categories). If SIAT's gas table includes filling stations, that part is counted twice, up to 243 kt CO2 in 2022 and about 340 kt
in 2025. SIAT's own note suggests that it does; the 2022 energy balance fits better if it does not. Nothing is subtracted, and the
ranges do not cover it.

Orchard growth: 2.1 tC per hectare a year up to 63, the IPCC 2006 values the national inventory uses, so the two stay comparable. The
IPCC's 2019 values for apple-type orchards are about five times lower. With them and 24% for roots, orchards would take up 24 kt CO2
in 2025, not 94, which is the low end of the range. The uptake is probably overstated: 63 tC is three times the 20.7 of the region's
juniper forest, and clearing hidden by new planting is not seen. Orchards standing in 2010 count as mature and take up nothing."""

# Error from sharing a regional total between districts, in percent. No source states these: they are judgement.
SHARE = {
    "gas": (30, "population x share of dwellings with gas"),
    "lpg": (40, "population x share of dwellings without gas"),
    "population": (40, "population"),
    "cows": (30, "milk output by district, January-September 2026"),
    "herd": (40, "livestock slaughtered by district, January-September 2026"),
    "crops": (40, "sown area by district; 2021 shares held from 2022"),
    "orchards": (40, "fruit area by district; 2021 shares held from 2022"),
}

# scope, sector, subsector, gas, reason
NOT_INCLUDED = [
    ("scope_1", "stationary_energy", "coal", "CO2", "no regional coal figures; the national inventory withholds its fuel split (p. 60)"),
    ("scope_1", "stationary_energy", "firewood_and_dung", "CH4", "no regional figures"),
    ("scope_1", "stationary_energy", "industry_other_than_cement", "CO2",
     "only the part burning distributed gas is included, under natural gas; other fuels are not published by region"),
    ("scope_1", "stationary_energy", "farm_machinery", "CO2",
     "the national farm fuel series jumps from 0.1 to 1.1 Mt between 2019 and 2022, so no share of it can be trusted"),
    ("scope_1", "stationary_energy", "gas_transmission_leaks", "CH4_fossil", "pipeline throughput by region is not published"),
    ("scope_1", "transportation", "rail_and_pipelines", "CO2", "no regional figures"),
    ("scope_1", "waste", "industrial_landfill", "CH4", "national total sits mostly at mines outside Jizzakh; no regional split"),
    ("scope_1", "waste", "industrial_wastewater", "CH4", "no regional figures"),
    ("scope_1", "ippu", "lime_glass_bricks", "CO2", "known sites are on the map; none publishes output or fuel"),
    ("scope_1", "ippu", "fluorinated_gases", "HFC", "no regional figures"),
    ("scope_1", "afolu", "poultry_pigs_donkeys", "CH4", "regional head counts are not published"),
    ("scope_1", "afolu", "rice_and_crop_residues", "CH4", "no regional figures; crop residues are 0.2% of soil N2O nationally"),
    ("lulucf", "afolu", "saxaul_and_shrubs", "CO2", "growth rates exist, but no reliable map of where they grow"),
    ("lulucf", "afolu", "soil_carbon", "CO2", "no measurements for these soils"),
]

# Plants and sites without a figure, by the kind in point_sources.subsector: the gap above that each one belongs to.
SITES = {"lime": "lime_glass_bricks", "glass": "lime_glass_bricks", "bricks": "lime_glass_bricks", "heat": "lime_glass_bricks",
         "vehicles": "industry_other_than_cement", "compressor": "gas_transmission_leaks", "dump": "dump_sites"}
DUMPS = ("scope_1", "waste", "dump_sites", "CH4",
         "the methane is in household landfill, shared by population; how much belongs to this dump is unknown")


@dataclass
class Rows:
    """Collects observations and writes them in one batch."""

    years: range = YEARS
    rows: list[dict] = field(default_factory=list)

    def add(self, **row) -> None:
        self.rows.append(row)

    def shared(self, totals: Mapping[int, float], weights: Callable[[int], dict[str, float]], share: str,
               low_high: tuple[float, float], *, years: Iterable[int] | None = None, activity: tuple[Mapping[int, float], str], breaks: tuple[int, ...] = (), gas: str,
               **row) -> None:
        """One regional total a year, split between districts. The activity behind it (figures, unit) is split the same way."""
        pct, how = SHARE[share]
        key = "emissions_tco2e" if gas == "CO2e" else "mass_t"
        for year in years or self.years:
            behind = allocate(activity[0][year], weights(year))
            for code, value in allocate(totals[year], weights(year)).items():
                self.add(district=code, year=year, gas=gas, activity_value=behind[code], activity_unit=activity[1], uncertainty_low_pct=low_high[0], uncertainty_high_pct=low_high[1],
                         allocation_uncertainty_pct=pct, allocation_method=how, is_series_break=year in breaks,
                         data_tier=1, **{key: value}, **row)

    def write(self, conn: psycopg.Connection, run_id: int) -> None:
        columns = ["inventory_run_id", "spatial_unit_id", "point_source_id", "year", "gpc_sector", "subsector", "scope", "gas",
                   "activity_value", "activity_unit", "mass_t", "emissions_tco2e", "co2e_gwp_ar_version", "missing_reason",
                   "data_tier", "series_method", "allocation_method", "is_series_break", "uncertainty_low_pct",
                   "uncertainty_high_pct", "allocation_uncertainty_pct", "emission_factor_id", "snapshot_id", "source_ref"]
        units = dict(conn.execute("SELECT code, id FROM spatial_units WHERE unit_type = 'district'").fetchall())
        plants = dict(conn.execute("SELECT name, id FROM point_sources").fetchall())
        defaults = dict.fromkeys(columns) | {"inventory_run_id": run_id, "scope": "scope_1", "is_series_break": False,
                                             "series_method": "uncalibrated_proxy"}
        records = [defaults | {k: v for k, v in r.items() if k not in ("district", "plant")}
                   | {"spatial_unit_id": units.get(r.get("district")), "point_source_id": plants.get(r.get("plant"))}
                   for r in self.rows]
        with conn.cursor() as cur:
            cur.executemany(f"INSERT INTO activity_observations ({', '.join(columns)}) "
                            f"VALUES ({', '.join(f'%({c})s' for c in columns)})", records)


def national() -> dict[str, dict[int, float]]:
    rows = list(csv.DictReader(io.StringIO(snapshots.read(NATIONAL_FILE).decode())))
    return {k: {int(r["year"]): float(r[k]) for r in rows} for k in rows[0] if k != "year"}


def scaled(series: Mapping[int, float], country: Mapping[int, float], region: Mapping[int, float]) -> dict[int, float]:
    """National figure x Jizzakh's share of a driver. After the last national year its rate per unit of driver is held."""
    rate = siat.held({y: series[y] / country[y] for y in series})
    return {y: rate(y) * region[y] for y in YEARS}


def times(series: Mapping[int, float], factor: float) -> dict[int, float]:
    return {y: v * factor for y, v in series.items()}


def drivers(t: Mapping[str, siat.Table]) -> dict[str, Callable[[int], dict[str, float]]]:
    """What regional totals are shared by: a figure for every district, by year."""
    people = siat.on_current_boundaries(t["population"].districts)
    codes = sorted(people)
    crop_tables = [siat.on_current_boundaries(t[n].districts) for n in ("cotton", "grain", "vegetables", "fodder")]
    series = {
        "people": {c: people[c].__getitem__ for c in codes},
        "gas_access": {c: siat.held(t["gas_access"].districts[c]) for c in codes},
        "crops": {c: siat.held({y: sum(table[c][y] for table in crop_tables) for y in crop_tables[0][c]}) for c in codes},
        "fruit": {c: siat.held(s) for c, s in siat.on_current_boundaries(t["orchards"].districts).items()},
        "milk": {c: siat.held(t["milk_2026"].districts[c]) for c in codes},
        "meat": {c: siat.held(t["meat_2026"].districts[c]) for c in codes},
    }
    return {name: lambda year, of=of: {c: of[c](year) for c in codes} for name, of in series.items()}


def build(conn: psycopg.Connection, tag: str) -> int:
    ids = snapshots.register(conn)
    boundaries.load(conn, ids[boundaries.FILE])
    t = {name: siat.load(name) for name in siat.TABLES}
    snap = {name: ids[siat.file_name(name)] for name in siat.TABLES}
    # Only the grid factor changes between 2015 and 2025; any other factor with narrower validity needs a yearly lookup too.
    by_year = {y: load_factors(conn, y) for y in YEARS}
    factors, grid = by_year[YEARS[-1]], {y: of_year["grid_electricity", "CO2"] for y, of_year in by_year.items()}
    fixed = [{key: f["id"] for key, f in of_year.items() if key != ("grid_electricity", "CO2")} for of_year in by_year.values()]
    if any(ids_of_year != fixed[-1] for ids_of_year in fixed):
        raise ValueError("a factor changes inside the run's years: look factors up by year")

    def f(activity: str, gas: str | None = None) -> float:
        return factors[activity, gas]["value"]

    def u(activity: str, gas: str | None = None) -> tuple[float, float]:
        row = factors[activity, gas]
        return row["uncertainty_low_pct"], row["uncertainty_high_pct"]

    def fid(activity: str, gas: str | None = None) -> int:
        return factors[activity, gas]["id"]

    run_id = conn.execute("INSERT INTO inventory_runs (version_tag, gwp_ar_version, boundary_set, methodology_notes) "
                          "VALUES (%s, 'AR5', %s, %s) RETURNING id", [tag, boundaries.BOUNDARY_SET, METHODOLOGY]).fetchone()[0]
    out, nat = Rows(), national()

    share_by = drivers(t)
    by_population, by_crops, by_fruit, by_milk, by_meat = (share_by[k] for k in ("people", "crops", "fruit", "milk", "meat"))
    codes = sorted(by_population(YEARS[0]))

    def by_gas(year): return {c: n * share_by["gas_access"](year)[c] for c, n in by_population(year).items()}
    def by_lpg(year): return {c: n * (100 - share_by["gas_access"](year)[c]) for c, n in by_population(year).items()}

    # ---------------------------------------------------------------- energy
    kilns = cement.load(YEARS, f("natural_gas_heat_content"), f("natural_gas", "CO2"), {y: g["value"] for y, g in grid.items()})
    # Kiln gas is booked at the kiln, so it leaves the total that is shared between homes.
    gas = {y: t["gas"].region[y] - sum(k.gas_mcm for k in kilns if k.year == y) for y in YEARS}
    heat = times(gas, f("natural_gas_heat_content"))
    energy = {"gpc_sector": "stationary_energy", "snapshot_id": snap["gas"], "source_ref": "SIAT 3728, gas released to consumers, less kiln gas"}
    for species, activity in (("CO2", "natural_gas"), ("CH4_fossil", "natural_gas_buildings"), ("N2O", "natural_gas_buildings")):
        out.shared(times(heat, f(activity, species)), by_gas, "gas", combine_pct((5, 5), u(activity, species)), gas=species, activity=(heat, "TJ"),
                   subsector="natural_gas", emission_factor_id=fid(activity, species), **energy)
    out.shared(times(gas, f("gas_distribution_leaks", "CH4_fossil")), by_gas, "gas", u("gas_distribution_leaks", "CH4_fossil"),
               gas="CH4_fossil", subsector="gas_distribution_leaks", activity=(gas, "mln_m3"), emission_factor_id=fid("gas_distribution_leaks", "CH4_fossil"), **energy)
    lpg = times({y: t["lpg"].region[y] for y in YEARS}, f("lpg_heat_content"))
    for species in ("CO2", "CH4_fossil", "N2O"):
        out.shared(times(lpg, f("lpg", species)), by_lpg, "lpg", combine_pct((5, 5), u("lpg", species)), gas=species, activity=(lpg, "TJ"),
                   subsector="lpg", emission_factor_id=fid("lpg", species), gpc_sector="stationary_energy",
                   snapshot_id=snap["lpg"], source_ref="SIAT 3729, liquefied gas supplied to consumers")

    kiln_gwh = {y: sum(k.co2_t for k in kilns if k.year == y and k.scope == "scope_2") / grid[y]["value"] / 1000 for y in YEARS}
    power = {y: Estimate(v, 5, 5) for y, v in t["electricity"].region.items()}
    # SIAT starts in 2016. One year back by population, with 15% yearly error taken by judgement.
    first = min(power)
    power |= {2015: surrogate_backcast(first, power[first], {y: t["population"].region[y] for y in (2015, first)}, 15)[2015]}
    mwh = {y: (power[y].value - kiln_gwh[y]) * 1000 for y in YEARS}
    for y, g in grid.items():
        # 10% by judgement for a published year; the year carried back has the wider range of its method.
        supplied = (10, 10) if power[y].method == "measured" else (power[y].low_pct, power[y].high_pct)
        out.shared(times(mwh, g["value"]), by_population, "population", years=[y], activity=(mwh, "MWh"),
                   series_method="uncalibrated_proxy" if power[y].method == "measured" else power[y].method,
                   low_high=combine_pct(supplied, (g["uncertainty_low_pct"], g["uncertainty_high_pct"])), gas="CO2", subsector="grid_electricity",
                   scope="scope_2", gpc_sector="stationary_energy", emission_factor_id=g["id"], snapshot_id=snap["electricity"],
                   source_ref="SIAT 2684 less the cement plants; 2015 carried back by population")

    # ---------------------------------------------------------------- transport and waste, scaled from the country
    country, region = t["population"].country, t["population"].region
    region_cars, residents = t["cars"].region, times(region, 1000)
    nat_ref = {"snapshot_id": ids[NATIONAL_FILE]}
    out.shared(times(scaled(nat["road_ggco2e"], t["cars"].country, t["cars"].region), 1000), by_population, "population", (36, 36), activity=(region_cars, "private cars"),
               gas="CO2e", co2e_gwp_ar_version="AR5", gpc_sector="transportation", subsector="road", **nat_ref,
               source_ref="National inventory Table 3.23 x Jizzakh's share of private cars (SIAT 3549); range is judgement: "
                          "a population share would give 40% more. May count gas-fuelled cars twice: see the run's notes")
    for column, species, gwp, subsector, spread, where in (
        ("household_landfill_ch4_ggco2e", "CH4", 28, "household_landfill", 55, "Table 7.4; range p. 211"),
        ("household_wastewater_ch4_ggco2e", "CH4", 28, "household_wastewater", 50, "Table 7.16; range is judgement"),
        ("household_wastewater_n2o_ggco2e", "N2O", 265, "household_wastewater", 90, "Table 7.16; range is judgement"),
    ):
        out.shared(times(scaled(nat[column], country, region), 1000 / gwp), by_population, "population", (spread, spread), gas=species, activity=(residents, "people"),
                   gpc_sector="waste", subsector=subsector, source_ref=f"National inventory {where}; per resident", **nat_ref)

    # ---------------------------------------------------------------- livestock
    cows = times({y: t["cows"].region[y] for y in YEARS}, 1000)
    herds = {
        "dairy_cattle": (cows, by_milk, "cows", "cows"),
        "other_cattle": ({y: t["cattle"].region[y] * 1000 - cows[y] for y in YEARS}, by_meat, "herd", "cattle"),
        # SIAT does not separate goats. Both have the same enteric factor and nearly the same manure factors.
        "sheep": (times({y: t["sheep_goats"].region[y] for y in YEARS}, 1000), by_meat, "herd", "sheep_goats"),
        "horses": ({y: t["horses"].region[y] for y in YEARS}, by_meat, "herd", "horses"),
    }
    # Indirect N2O is a ratio on top of the direct N2O, so its range counts only for its part of the sum.
    ratio = f("soils_indirect_ratio", "N2O")
    indirect = tuple(pct * ratio / (1 + ratio) for pct in u("soils_indirect_ratio", "N2O"))
    for animal, (heads, weights, share, table) in herds.items():
        farm = {"gpc_sector": "afolu", "snapshot_id": snap[table], "source_ref": f"SIAT {siat.TABLES[table][0]}, regional herd",
                "breaks": (CATTLE_BREAK,) if "cattle" in animal else ()}
        for part, species in (("enteric", "CH4"), ("manure", "CH4"), ("manure", "N2O")):
            name = f"{part}_{animal}"
            out.shared(times(heads, f(name, species)), weights, share, combine_pct((5, 5), u(name, species)), gas=species, activity=(heads, "head"),
                       subsector=name, emission_factor_id=fid(name, species), **farm)
        stored = f(f"manure_{animal}", "N2O") * f("manure_indirect_ratio", "N2O")
        excreted = f(f"nitrogen_excretion_{animal}")
        spread = excreted * f("manure_on_soils", "N2O") * (1 + ratio)
        out.shared(times(heads, stored + spread), weights, share, combine_pct((5, 5), u(f"nitrogen_excretion_{animal}"), u("manure_on_soils", "N2O"), indirect),
                   gas="N2O", activity=(heads, "head"), subsector=f"manure_on_soils_{animal}", emission_factor_id=fid("manure_on_soils", "N2O"), **farm)

    # ---------------------------------------------------------------- fertiliser
    irrigated, irrigated_nat = siat.held(t["irrigated_sown"].region), t["irrigated_sown"].country
    nitrogen = times(scaled(nat["fertiliser_n_kt"], irrigated_nat, {y: irrigated(y) for y in YEARS}), 1000)
    direct = f("managed_soils_direct", "N2O") * N2O_N_TO_N2O
    out.shared(times(nitrogen, direct * (1 + ratio)), by_crops, "crops",
               combine_pct((30, 30), u("managed_soils_direct", "N2O"), indirect), gas="N2O", activity=(nitrogen, "t N"), gpc_sector="afolu", subsector="fertiliser",
               emission_factor_id=fid("managed_soils_direct", "N2O"), snapshot_id=ids[NATIONAL_FILE],
               source_ref="National inventory Table 5.24 x Jizzakh's share of irrigated sown area (SIAT 2760, 2025 held at 2024)")

    # ---------------------------------------------------------------- land use
    land = {"scope": "lulucf", "gpc_sector": "afolu"}
    # Followed for the region as a whole: a fall in one district may be land changing hands, not trees being cleared.
    area = siat.held(t["orchards"].region)
    start = min(t["orchards"].region)
    flux = orchard_flux_tco2({y: area(y) for y in range(start, YEARS[-1] + 1)}, f("orchard_growth"), f("orchard_mature_stock"))
    for y in YEARS:
        # Only orchards standing in the first year have been cleared so far, at full stock. etl/workings.py raises when that ends.
        cleared = max(area(y - 1) - area(y), 0.0) * f("orchard_mature_stock") * C_TO_CO2
        out.shared(flux, by_fruit, "orchards", net_range_pct(cleared - flux[y], u("orchard_growth"), cleared, u("orchard_mature_stock")), years=[y],
                   gas="CO2", activity=({y: area(y)}, "ha"), subsector="orchards", emission_factor_id=fid("orchard_growth"), snapshot_id=snap["orchards"],
                   source_ref="SIAT 2043, fruit area from 2010, 2025 held at 2024. Each planting is followed by age, so the flux is not area x one rate", **land)
    woods = land_cover.forest()
    growth, stock = f("forest_growth_juniper"), f("forest_stock_juniper")
    for code in codes:
        for year in YEARS:
            out.add(district=code, year=year, subsector="annual_cropland", gas="CO2", mass_t=annual_cropland_flux_tco2(0), data_tier=1,
                    uncertainty_low_pct=0, uncertainty_high_pct=0, source_ref="Annual crops release what they take up: zero on any area, so no activity figure is stored", **land)
            lost = woods[code][f"loss_{year}"]
            released = lost * stock * C_TO_CO2
            flux = forest_flux_tco2(woods[code]["mask"], growth, lost, stock, "hansen")
            low, high = net_range_pct(released - flux, combine_pct((30, 30), u("forest_growth_juniper")), released, combine_pct((30, 30), u("forest_stock_juniper")))
            out.add(district=code, year=year, subsector="forest", gas="CO2", data_tier=1, uncertainty_low_pct=low, uncertainty_high_pct=high,
                    mass_t=flux, activity_value=woods[code]["mask"],
                    activity_unit="ha", emission_factor_id=fid("forest_growth_juniper"), snapshot_id=ids[land_cover.FOREST_FILE],
                    source_ref="Fixed forest mask (Hansen and WorldCover agreeing); loss from Hansen; juniper rates", **land)
            for scope, sector, subsector, species, reason in NOT_INCLUDED:
                out.add(district=code, year=year, scope=scope, gpc_sector=sector, subsector=subsector, gas=species,
                        missing_reason=reason, data_tier=1, source_ref="not estimated")

    gaps = {gap[2]: gap for gap in (*NOT_INCLUDED, DUMPS)}
    for name, kind in conn.execute("SELECT name, subsector FROM point_sources WHERE subsector <> 'cement'").fetchall():
        for year in YEARS:
            if kind == "solar":
                out.add(plant=name, year=year, gpc_sector="stationary_energy", subsector="solar_power", gas="CO2", mass_t=0, data_tier=1,
                        uncertainty_low_pct=0, uncertainty_high_pct=0, source_ref="Burns no fuel. Its power is in the grid factor")
                continue
            scope, sector, subsector, species, reason = gaps[SITES[kind]]
            out.add(plant=name, year=year, scope=scope, gpc_sector=sector, subsector=subsector, gas=species, missing_reason=reason,
                    data_tier=1, source_ref="not estimated")
    for year in range(YEARS[0], cement.SURVEY_YEAR):
        out.add(plant=cement.DAL, year=year, gpc_sector="ippu", subsector="cement_dal_teknik_zomin", gas="CO2",
                missing_reason=cement.DAL_BEFORE_SURVEY, data_tier=1, source_ref=cement.SOURCE)

    for k in kilns:
        low, high = k.range_pct
        out.add(plant=k.plant, year=k.year, scope=k.scope, gpc_sector=k.sector, subsector=k.subsector, gas="CO2", mass_t=k.co2_t,
                activity_value=k.cement_t, activity_unit="t cement",
                uncertainty_low_pct=low, uncertainty_high_pct=high,
                data_tier=2 if k.method == "measured" else 1, series_method=k.method, is_series_break=k.is_break,
                snapshot_id=ids[cement.SURVEY if k.year == cement.SURVEY_YEAR else cement.HISTORY], source_ref=k.note)
    out.write(conn, run_id)
    _indicators(conn, run_id, t, siat.on_current_boundaries(t["population"].districts), snap, woods, stock, ids)
    return run_id


def _indicators(conn, run_id, t, people, snap, woods, stock, ids) -> None:
    unit = dict(conn.execute("SELECT code, id FROM spatial_units").fetchall())
    population = people | {siat.REGION: t["population"].region}
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO unit_indicators VALUES (%s, %s, %s, 'population', 'people', %s, NULL, %s, %s)", [
            [run_id, unit[c], y, s[y] * 1000, snap["population"], "SIAT 246, 1 January; Zomin and Zarbdor before 2018 on today's boundaries"]
            for c, s in population.items() for y in YEARS])
        cover, ndvi = land_cover.cover(), greenness.load()
        for year in greenness.YEARS:  # the region is the average of its districts, weighted by area
            seen = [v for (_, y), v in ndvi.items() if y == year]
            ndvi[siat.REGION, year] = (sum(n * ha for n, ha in seen) / sum(ha for _, ha in seen), sum(ha for _, ha in seen))
        rows = []
        for (code, year), ha in cover.items():
            loss = woods[code][f"loss_{year}"]
            rows.append((code, year, ha | {"loss": loss, "stock": (woods[code]["mask"]) * stock}))
        for year in sorted({y for _, y in cover}):
            parts = [r for _, y, r in rows if y == year]
            rows.append((siat.REGION, year, {k: sum(p[k] for p in parts) for k in parts[0]}))
        cur.executemany(
            "INSERT INTO land_cover_metrics (inventory_run_id, spatial_unit_id, year, tree_ha, grass_ha, wetland_ha, crop_ha, built_ha, "
            "water_ha, bare_ha, ndvi_p90, tree_to_non_tree_loss_ha, loss_evidence, biomass_stock_tc, snapshot_id, source_ref) "
            "VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, 'hansen', %s, %s, %s)",
            [[run_id, unit[c], y, h["tree"], h["grass"], h["wetland"], h["crop"], h["built"], h["water"], h["bare"],
              ndvi.get((c, y), (None,))[0], h["loss"], h["stock"], ids[land_cover.COVER_FILE],
              ("Esri yearly map; rangeland is stored as grass and includes shrubs. Loss: Hansen. "
              "Stock: fixed forest mask x juniper stock, trees outside it not counted. "
              f"ndvi_p90, from 2019: {greenness.SOURCE}")] for c, y, h in rows])


def table(conn: psycopg.Connection, run_id: int, year: int) -> str:
    """The check table: tonnes CO2e, with ranges for Scope 1 and net."""
    rows = conn.execute(
        "SELECT u.name_en, p.* FROM passport_values p JOIN spatial_units u ON u.id = p.spatial_unit_id "
        "WHERE inventory_run_id = %s AND year = %s ORDER BY u.unit_type = 'region', gross_scope1_tco2e DESC", [run_id, year])
    names = [d.name for d in rows.description]
    lines = [f"{year}, thousand tonnes CO2e{'':10}Scope 1    (range)        Scope 2  Land use     Net    (range)       t/person"]
    for r in rows:
        p = dict(zip(names, r, strict=True))
        def k(key, p=p): return f"{p[key] / 1000:,.0f}"
        lines.append(f"{p['name_en'][:32]:32} {k('gross_scope1_tco2e'):>8} {k('scope1_low_tco2e') + '-' + k('scope1_high_tco2e'):>14} "
                     f"{k('gross_scope2_tco2e'):>10} {p['lulucf_net_flux_tco2e'] / 1000:>9.1f} {k('net_territorial_tco2e'):>8} "
                     f"{k('uncertainty_low_tco2e') + '-' + k('uncertainty_high_tco2e'):>14} {p['tco2e_per_capita']:>8.1f}")
    return "\n".join(lines)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--refresh", action="store_true", help="download every source again first (about a minute, needs --group satellite)")
    parser.add_argument("--tag", default=f"baseline-{datetime.now(UTC):%Y%m%d-%H%M%S}")
    parser.add_argument("--if-missing", action="store_true", help="do nothing when a run with this tag exists")
    args = parser.parse_args()
    if args.refresh:
        siat.refresh()
        boundaries.refresh()
        land_cover.refresh()
    with psycopg.connect(os.environ.get("DATABASE_URL", DEFAULT_DATABASE_URL)) as connection:
        if args.if_missing and connection.execute("SELECT 1 FROM inventory_runs WHERE version_tag = %s", [args.tag]).fetchone():
            print(f"Run '{args.tag}' is already there")
            raise SystemExit(0)
        seed(connection)
        new_run = build(connection, args.tag)
        print(f"Run {new_run}, '{args.tag}', unpublished\n")
        print(table(connection, new_run, YEARS[-1]))
