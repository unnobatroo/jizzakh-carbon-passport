"""What a run says about itself: how it was made, and what it leaves out and why."""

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

Ranges: a cement plant's process, fuel and electricity rows share one output estimate before 2025, so that part of their error
moves together. For manure on soils, the rates for storage and for spreading each count only for their own part of the sum.

District values: shares of regional totals. Ranges marked 'judgement' in the sources are the compiler's own.

Possible double count: the national inventory puts 53% of 2022 road emissions down to compressed natural gas (its Table A.3.1 and
key categories). If SIAT's gas table includes filling stations, that part is counted twice, up to 243 kt CO2 in 2022 and about 340 kt
in 2025. SIAT's own note suggests that it does; the 2022 energy balance fits better if it does not. Nothing is subtracted, and the
ranges do not cover it.

Orchard growth: 2.1 tC per hectare a year up to 63, the IPCC 2006 values the national inventory uses, so the two stay comparable. The
IPCC's 2019 values for apple-type orchards are about five times lower. With them and 24% for roots, orchards would take up 24 kt CO2
in 2025, not 94, which is the low end of the range. The uptake is probably overstated: 63 tC is three times the 20.7 of the region's
juniper forest, and clearing hidden by new planting is not seen. Orchards standing in 2010 count as mature and take up nothing."""

# scope, sector, subsector, gas, reason
NOT_INCLUDED = [
    (
        "scope_1",
        "stationary_energy",
        "coal",
        "CO2",
        "no regional coal figures; the national inventory withholds its fuel split (p. 60)",
    ),
    ("scope_1", "stationary_energy", "firewood_and_dung", "CH4", "no regional figures"),
    (
        "scope_1",
        "stationary_energy",
        "industry_other_than_cement",
        "CO2",
        "only the part burning distributed gas is included, under natural gas; other fuels are not published by region",
    ),
    (
        "scope_1",
        "stationary_energy",
        "farm_machinery",
        "CO2",
        "the national farm fuel series jumps from 0.1 to 1.1 Mt between 2019 and 2022, so no share of it can be trusted",
    ),
    (
        "scope_1",
        "stationary_energy",
        "gas_transmission_leaks",
        "CH4_fossil",
        "pipeline throughput by region is not published",
    ),
    ("scope_1", "transportation", "rail_and_pipelines", "CO2", "no regional figures"),
    (
        "scope_1",
        "waste",
        "industrial_landfill",
        "CH4",
        "national total sits mostly at mines outside Jizzakh; no regional split",
    ),
    ("scope_1", "waste", "industrial_wastewater", "CH4", "no regional figures"),
    ("scope_1", "ippu", "lime_glass_bricks", "CO2", "known sites are on the map; none publishes output or fuel"),
    ("scope_1", "ippu", "fluorinated_gases", "HFC", "no regional figures"),
    ("scope_1", "afolu", "poultry_pigs_donkeys", "CH4", "regional head counts are not published"),
    (
        "scope_1",
        "afolu",
        "rice_and_crop_residues",
        "CH4",
        "no regional figures; crop residues are 0.2% of soil N2O nationally",
    ),
    ("lulucf", "afolu", "saxaul_and_shrubs", "CO2", "growth rates exist, but no reliable map of where they grow"),
    ("lulucf", "afolu", "soil_carbon", "CO2", "no measurements for these soils"),
]

# Plants and sites without a figure, by the kind in point_sources.subsector: the gap above that each one belongs to.
SITES = {
    "lime": "lime_glass_bricks",
    "glass": "lime_glass_bricks",
    "bricks": "lime_glass_bricks",
    "heat": "lime_glass_bricks",
    "vehicles": "industry_other_than_cement",
    "compressor": "gas_transmission_leaks",
    "dump": "dump_sites",
}
DUMPS = (
    "scope_1",
    "waste",
    "dump_sites",
    "CH4",
    "the methane is in household landfill, shared by population; how much belongs to this dump is unknown",
)
