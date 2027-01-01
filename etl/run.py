"""Build one unpublished inventory run for all 13 districts: `python -m etl.run [--refresh] [--tag NAME]`.

Regional totals are official where they exist. Districts get a share of them, and every shared row says how.
Sectors without a usable figure are written as missing, with the reason, so no passport looks complete when it is not.
"""

import argparse
import os
from datetime import UTC, datetime
from math import hypot

import psycopg

from etl import boundaries, cement, indicators, land_cover, siat, snapshots
from etl.calc_engine import (
    C_TO_CO2,
    N2O_N_TO_N2O,
    Estimate,
    annual_cropland_flux_tco2,
    combine_pct,
    forest_flux_tco2,
    net_range_pct,
    orchard_flux_tco2,
    surrogate_backcast,
)
from etl.observations import Rows
from etl.run_notes import DUMPS, METHODOLOGY, NOT_INCLUDED, SITES
from etl.seed import DEFAULT_DATABASE_URL, load_factors, seed
from etl.shares import NATIONAL_FILE, YEARS, drivers, national, scaled, times

CATTLE_BREAK = 2025  # the regional herd falls 17% in one year; cause unconfirmed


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
    power = {y: Estimate(v, 10, 10) for y, v in t["electricity"].region.items()}
    # 10% by judgement. SIAT starts in 2016: one year back by population, with 15% yearly error taken by judgement.
    first = min(power)
    power |= {2015: surrogate_backcast(first, power[first], {y: t["population"].region[y] for y in (2015, first)}, 15)[2015]}
    mwh = {y: (power[y].value - kiln_gwh[y]) * 1000 for y in YEARS}
    for y, g in grid.items():
        out.shared(times(mwh, g["value"]), by_population, "population", years=[y], activity=(mwh, "MWh"),
                   series_method="uncalibrated_proxy" if power[y].method == "measured" else power[y].method,
                   low_high=combine_pct((power[y].low_pct, power[y].high_pct), (g["uncertainty_low_pct"], g["uncertainty_high_pct"])), gas="CO2", subsector="grid_electricity",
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
        # The herd and its nitrogen stand behind both parts of the sum. The rates differ, so each counts only for its own part.
        rates = (spread, combine_pct(u("manure_on_soils", "N2O"), indirect)), (stored, combine_pct(u(f"manure_{animal}", "N2O"), u("manure_indirect_ratio", "N2O")))
        both = tuple(hypot(*(mass * pct[side] for mass, pct in rates)) / (stored + spread) for side in (0, 1))
        out.shared(times(heads, stored + spread), weights, share, combine_pct((5, 5), u(f"nitrogen_excretion_{animal}"), both),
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
            flux = forest_flux_tco2(standing := land_cover.standing(woods[code], year), growth, lost, stock, "hansen")
            low, high = net_range_pct(released - flux, combine_pct((30, 30), u("forest_growth_juniper")), released, combine_pct((30, 30), u("forest_stock_juniper")))
            out.add(district=code, year=year, subsector="forest", gas="CO2", data_tier=1, uncertainty_low_pct=low, uncertainty_high_pct=high,
                    mass_t=flux, activity_value=standing,
                    activity_unit="ha", emission_factor_id=fid("forest_growth_juniper"), snapshot_id=ids[land_cover.FOREST_FILE],
                    source_ref="Forest where Hansen and WorldCover agree, less what Hansen shows as lost in earlier years; juniper rates", **land)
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
                uncertainty_low_pct=low, uncertainty_high_pct=high, output_low_pct=k.output_pct[0], output_high_pct=k.output_pct[1],
                data_tier=2 if k.method == "measured" else 1, series_method=k.method, is_series_break=k.is_break,
                snapshot_id=ids[cement.SURVEY if k.year == cement.SURVEY_YEAR else cement.HISTORY], source_ref=k.note)
    out.write(conn, run_id)
    indicators.write(conn, run_id, t, siat.on_current_boundaries(t["population"].districts), snap, woods, stock, ids)
    return run_id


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
