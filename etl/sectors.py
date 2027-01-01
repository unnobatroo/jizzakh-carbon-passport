"""The sums of a run, one function a sector. Each adds its rows; none of them touches the database.

Regional totals are official where they exist. Districts get a share of them, and every shared row says how.
"""

from collections.abc import Collection
from math import hypot

from etl import cement, land_cover, siat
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
from etl.inputs import Inputs
from etl.observations import Rows
from etl.run_notes import DUMPS, NOT_INCLUDED, SITES
from etl.shares import YEARS, scaled, times

CATTLE_BREAK = 2025  # the regional herd falls 17% in one year; cause unconfirmed
STATISTICS_RANGE = (5, 5)  # judgement, for official fuel and herd totals
FOREST_AREA_RANGE = (30, 30)  # judgement


def fuels(data: Inputs, out: Rows, kilns: Collection[cement.Source]) -> None:
    """Gas and LPG. Kiln gas is booked at the kiln, so it leaves the total that is shared between homes."""
    gas = {y: v - sum(k.gas_mcm for k in kilns if k.year == y) for y, v in data.region("gas").items()}
    gas_heat = times(gas, data.factor("natural_gas_heat_content"))
    from_gas = {
        "gpc_sector": "stationary_energy",
        "snapshot_id": data.table_id("gas"),
        "source_ref": "SIAT 3728, gas released to consumers, less kiln gas",
    }
    for species, activity in (
        ("CO2", "natural_gas"),
        ("CH4_fossil", "natural_gas_buildings"),
        ("N2O", "natural_gas_buildings"),
    ):
        out.shared(
            "gas",
            times(gas_heat, data.factor(activity, species)),
            combine_pct(STATISTICS_RANGE, data.factor_range(activity, species)),
            activity=gas_heat,
            unit="TJ",
            gas=species,
            subsector="natural_gas",
            emission_factor_id=data.factor_id(activity, species),
            **from_gas,
        )
    leaks = ("gas_distribution_leaks", "CH4_fossil")
    out.shared(
        "gas",
        times(gas, data.factor(*leaks)),
        data.factor_range(*leaks),
        activity=gas,
        unit="mln_m3",
        gas="CH4_fossil",
        subsector="gas_distribution_leaks",
        emission_factor_id=data.factor_id(*leaks),
        **from_gas,
    )
    lpg_heat = times(data.region("lpg"), data.factor("lpg_heat_content"))
    for species in ("CO2", "CH4_fossil", "N2O"):
        out.shared(
            "lpg",
            times(lpg_heat, data.factor("lpg", species)),
            combine_pct(STATISTICS_RANGE, data.factor_range("lpg", species)),
            activity=lpg_heat,
            unit="TJ",
            gas=species,
            subsector="lpg",
            gpc_sector="stationary_energy",
            emission_factor_id=data.factor_id("lpg", species),
            snapshot_id=data.table_id("lpg"),
            source_ref="SIAT 3729, liquefied gas supplied to consumers",
        )


def electricity(data: Inputs, out: Rows, kilns: Collection[cement.Source]) -> None:
    """Grid power, less what the cement plants used: that is booked at the plants."""
    grid = data.grid
    plants_gwh = {
        y: sum(k.co2_t for k in kilns if k.year == y and k.scope == "scope_2") / grid[y]["value"] / 1000 for y in YEARS
    }
    power = {y: Estimate(v, 10, 10) for y, v in data.tables["electricity"].region.items()}  # 10% by judgement
    # SIAT starts in 2016: one year back by population, with 15% yearly error taken by judgement.
    first = min(power)
    people = data.region("population")
    power |= {2015: surrogate_backcast(first, power[first], {y: people[y] for y in (2015, first)}, 15)[2015]}
    mwh = {y: (power[y].value - plants_gwh[y]) * 1000 for y in YEARS}
    for y, factor in grid.items():
        out.shared(
            "population",
            times(mwh, factor["value"]),
            combine_pct(
                (power[y].low_pct, power[y].high_pct), (factor["uncertainty_low_pct"], factor["uncertainty_high_pct"])
            ),
            years=[y],
            activity=mwh,
            unit="MWh",
            gas="CO2",
            subsector="grid_electricity",
            scope="scope_2",
            gpc_sector="stationary_energy",
            series_method="uncalibrated_proxy" if power[y].method == "measured" else power[y].method,
            emission_factor_id=factor["id"],
            snapshot_id=data.table_id("electricity"),
            source_ref="SIAT 2684 less the cement plants; 2015 carried back by population",
        )


def transport(data: Inputs, out: Rows) -> None:
    cars = data.tables["cars"]
    out.shared(
        "population",
        times(scaled(data.national["road_ggco2e"], cars.country, cars.region), 1000),
        (36, 36),
        activity=cars.region,
        unit="private cars",
        gas="CO2e",
        co2e_gwp_ar_version="AR5",
        gpc_sector="transportation",
        subsector="road",
        snapshot_id=data.national_id,
        source_ref="National inventory Table 3.23 x Jizzakh's share of private cars (SIAT 3549); range is judgement: "
        "a population share would give 40% more. May count gas-fuelled cars twice: see the run's notes",
    )


def waste(data: Inputs, out: Rows) -> None:
    people = data.tables["population"]
    residents = data.region("population", 1000)
    # The national inventory states these in CO2e, with AR5 potentials.
    for column, species, gwp, subsector, spread, where in (
        ("household_landfill_ch4_ggco2e", "CH4", 28, "household_landfill", 55, "Table 7.4; range p. 211"),
        ("household_wastewater_ch4_ggco2e", "CH4", 28, "household_wastewater", 50, "Table 7.16; range is judgement"),
        ("household_wastewater_n2o_ggco2e", "N2O", 265, "household_wastewater", 90, "Table 7.16; range is judgement"),
    ):
        out.shared(
            "population",
            times(scaled(data.national[column], people.country, people.region), 1000 / gwp),
            (spread, spread),
            activity=residents,
            unit="people",
            gas=species,
            gpc_sector="waste",
            subsector=subsector,
            snapshot_id=data.national_id,
            source_ref=f"National inventory {where}; per resident",
        )


def _soils_indirect_range(data: Inputs) -> tuple[float, float]:
    """Indirect N2O is a ratio on top of the direct N2O, so its range counts only for its part of the sum."""
    ratio = data.factor("soils_indirect_ratio", "N2O")
    low, high = data.factor_range("soils_indirect_ratio", "N2O")
    return low * ratio / (1 + ratio), high * ratio / (1 + ratio)


def _manure_on_soils(data: Inputs, animal: str) -> tuple[float, tuple[float, float]]:
    """Tonnes of N2O a head from manure nitrogen, spread on fields or lost from storage, and the range."""
    indirect_ratio = data.factor("soils_indirect_ratio", "N2O")
    nitrogen = data.factor(f"nitrogen_excretion_{animal}")
    spread = nitrogen * data.factor("manure_on_soils", "N2O") * (1 + indirect_ratio)
    stored = data.factor(f"manure_{animal}", "N2O") * data.factor("manure_indirect_ratio", "N2O")
    # The herd and its nitrogen stand behind both parts of the sum. The rates differ, so each counts only for its own part.
    parts = (
        (spread, combine_pct(data.factor_range("manure_on_soils", "N2O"), _soils_indirect_range(data))),
        (
            stored,
            combine_pct(
                data.factor_range(f"manure_{animal}", "N2O"), data.factor_range("manure_indirect_ratio", "N2O")
            ),
        ),
    )
    low, high = (hypot(*(mass * pct[side] for mass, pct in parts)) / (stored + spread) for side in (0, 1))
    rates = combine_pct(STATISTICS_RANGE, data.factor_range(f"nitrogen_excretion_{animal}"), (low, high))
    return stored + spread, rates


def livestock(data: Inputs, out: Rows) -> None:
    cows = data.region("cows", 1000)
    herds = {  # animal: heads, the rule that shares them, their SIAT table
        "dairy_cattle": (cows, "cows", "cows"),
        "other_cattle": ({y: n - cows[y] for y, n in data.region("cattle", 1000).items()}, "herd", "cattle"),
        # SIAT does not separate goats. Both have the same enteric factor and nearly the same manure factors.
        "sheep": (data.region("sheep_goats", 1000), "herd", "sheep_goats"),
        "horses": (data.region("horses"), "herd", "horses"),
    }
    for animal, (heads, rule, table) in herds.items():
        herd = {
            "activity": heads,
            "unit": "head",
            "gpc_sector": "afolu",
            "snapshot_id": data.table_id(table),
            "source_ref": f"SIAT {siat.TABLES[table][0]}, regional herd",
            "breaks": (CATTLE_BREAK,) if "cattle" in animal else (),
        }
        for part, species in (("enteric", "CH4"), ("manure", "CH4"), ("manure", "N2O")):
            name = f"{part}_{animal}"
            out.shared(
                rule,
                times(heads, data.factor(name, species)),
                combine_pct(STATISTICS_RANGE, data.factor_range(name, species)),
                gas=species,
                subsector=name,
                emission_factor_id=data.factor_id(name, species),
                **herd,
            )
        rate, range_pct = _manure_on_soils(data, animal)
        out.shared(
            rule,
            times(heads, rate),
            range_pct,
            gas="N2O",
            subsector=f"manure_on_soils_{animal}",
            emission_factor_id=data.factor_id("manure_on_soils", "N2O"),
            **herd,
        )


def fertiliser(data: Inputs, out: Rows) -> None:
    fields = data.tables["irrigated_sown"]
    irrigated = siat.held(fields.region)
    nitrogen = times(scaled(data.national["fertiliser_n_kt"], fields.country, {y: irrigated(y) for y in YEARS}), 1000)
    direct = data.factor("managed_soils_direct", "N2O") * N2O_N_TO_N2O
    out.shared(
        "crops",
        times(nitrogen, direct * (1 + data.factor("soils_indirect_ratio", "N2O"))),
        combine_pct((30, 30), data.factor_range("managed_soils_direct", "N2O"), _soils_indirect_range(data)),
        activity=nitrogen,
        unit="t N",
        gas="N2O",
        gpc_sector="afolu",
        subsector="fertiliser",
        emission_factor_id=data.factor_id("managed_soils_direct", "N2O"),
        snapshot_id=data.national_id,
        source_ref="National inventory Table 5.24 x Jizzakh's share of irrigated sown area (SIAT 2760, 2025 held at 2024)",
    )


def orchards(data: Inputs, out: Rows) -> None:
    """Followed for the region as a whole: a fall in one district may be land changing hands, not trees being cleared."""
    planted = data.tables["orchards"].region
    area = siat.held(planted)
    growth, stock = data.factor("orchard_growth"), data.factor("orchard_mature_stock")
    flux = orchard_flux_tco2({y: area(y) for y in range(min(planted), YEARS[-1] + 1)}, growth, stock)
    for y in YEARS:
        # Only orchards standing in the first year have been cleared so far, at full stock. etl/workings.py raises when that ends.
        cleared = max(area(y - 1) - area(y), 0.0) * stock * C_TO_CO2
        out.shared(
            "orchards",
            flux,
            net_range_pct(
                cleared - flux[y],
                data.factor_range("orchard_growth"),
                cleared,
                data.factor_range("orchard_mature_stock"),
            ),
            years=[y],
            activity={y: area(y)},
            unit="ha",
            gas="CO2",
            scope="lulucf",
            gpc_sector="afolu",
            subsector="orchards",
            emission_factor_id=data.factor_id("orchard_growth"),
            snapshot_id=data.table_id("orchards"),
            source_ref="SIAT 2043, fruit area from 2010, 2025 held at 2024. Each planting is followed by age, so the flux is "
            "not area x one rate",
        )


def forest(data: Inputs, out: Rows) -> None:
    growth, stock = data.factor("forest_growth_juniper"), data.factor("forest_stock_juniper")
    growth_range = combine_pct(FOREST_AREA_RANGE, data.factor_range("forest_growth_juniper"))
    stock_range = combine_pct(FOREST_AREA_RANGE, data.factor_range("forest_stock_juniper"))
    for code, woods in land_cover.forest().items():
        for year in YEARS:
            standing, lost = land_cover.standing(woods, year), woods[f"loss_{year}"]
            flux = forest_flux_tco2(standing, growth, lost, stock, "hansen")
            released = lost * stock * C_TO_CO2
            low, high = net_range_pct(released - flux, growth_range, released, stock_range)
            out.add(
                district=code,
                year=year,
                scope="lulucf",
                gpc_sector="afolu",
                subsector="forest",
                gas="CO2",
                mass_t=flux,
                activity_value=standing,
                activity_unit="ha",
                data_tier=1,
                uncertainty_low_pct=low,
                uncertainty_high_pct=high,
                emission_factor_id=data.factor_id("forest_growth_juniper"),
                snapshot_id=data.snapshot_ids[land_cover.FOREST_FILE],
                source_ref="Forest where Hansen and WorldCover agree, less what Hansen shows as lost in earlier years; "
                "juniper rates",
            )


def cropland(districts: Collection[str], out: Rows) -> None:
    for code in districts:
        for year in YEARS:
            out.add(
                district=code,
                year=year,
                scope="lulucf",
                gpc_sector="afolu",
                subsector="annual_cropland",
                gas="CO2",
                mass_t=annual_cropland_flux_tco2(0),
                data_tier=1,
                uncertainty_low_pct=0,
                uncertainty_high_pct=0,
                source_ref="Annual crops release what they take up: zero on any area, so no activity figure is stored",
            )


def cement_plants(data: Inputs, out: Rows, kilns: Collection[cement.Source]) -> None:
    for k in kilns:
        out.add(
            plant=k.plant,
            year=k.year,
            scope=k.scope,
            gpc_sector=k.sector,
            subsector=k.subsector,
            gas="CO2",
            mass_t=k.co2_t,
            activity_value=k.cement_t,
            activity_unit="t cement",
            uncertainty_low_pct=k.range_pct[0],
            uncertainty_high_pct=k.range_pct[1],
            output_low_pct=k.output_pct[0],
            output_high_pct=k.output_pct[1],
            data_tier=2 if k.method == "measured" else 1,
            series_method=k.method,
            is_series_break=k.is_break,
            snapshot_id=data.snapshot_ids[cement.SURVEY if k.year == cement.SURVEY_YEAR else cement.HISTORY],
            source_ref=k.note,
        )


def not_estimated(districts: Collection[str], sites: Collection[tuple[str, str]], out: Rows) -> None:
    """What is left out, written down with the reason, so that no passport looks complete when it is not.

    `sites` are the plants besides cement: name and kind.
    """

    def missing(gap: tuple[str, str, str, str, str], **where) -> None:
        scope, sector, subsector, gas, reason = gap
        out.add(
            **where,
            scope=scope,
            gpc_sector=sector,
            subsector=subsector,
            gas=gas,
            missing_reason=reason,
            data_tier=1,
            source_ref="not estimated",
        )

    gaps = {gap[2]: gap for gap in (*NOT_INCLUDED, DUMPS)}
    for year in YEARS:
        for code in districts:
            for gap in NOT_INCLUDED:
                missing(gap, district=code, year=year)
        for name, kind in sites:
            if kind != "solar":
                missing(gaps[SITES[kind]], plant=name, year=year)
                continue
            out.add(
                plant=name,
                year=year,
                gpc_sector="stationary_energy",
                subsector="solar_power",
                gas="CO2",
                mass_t=0,
                data_tier=1,
                uncertainty_low_pct=0,
                uncertainty_high_pct=0,
                source_ref="Burns no fuel. Its power is in the grid factor",
            )
    for year in range(YEARS[0], cement.SURVEY_YEAR):
        out.add(
            plant=cement.DAL,
            year=year,
            gpc_sector="ippu",
            subsector="cement_dal_teknik_zomin",
            gas="CO2",
            missing_reason=cement.DAL_BEFORE_SURVEY,
            data_tier=1,
            source_ref=cement.SOURCE,
        )
