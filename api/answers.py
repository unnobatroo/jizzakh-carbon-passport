"""The shape of every answer the API gives."""

from datetime import datetime
from typing import Literal

from pydantic import BaseModel


class Figure(BaseModel):
    value: float | None
    low: float | None
    high: float | None


class Run(BaseModel):
    version_tag: str
    created_at: datetime
    gwp_ar_version: Literal["AR5", "AR6"]
    is_published: bool
    methodology_notes: str


class Unit(BaseModel):
    code: str
    unit_type: str
    name_en: str
    name_uz: str | None
    name_ru: str | None


class Figures(BaseModel):
    """Four separate figures, tonnes CO2e. Scope 2 is never part of the net balance."""

    year: int
    gross_scope1_tco2e: Figure
    gross_scope2_tco2e: Figure
    lulucf_net_flux_tco2e: Figure
    net_territorial_tco2e: Figure
    removals_share_of_gross_pct: float | None
    tco2e_per_capita: float | None
    tco2e_per_km2: float | None
    vegetation_cover_pct: float | None
    ndvi_p90: float | None  # peak greenness: an indicator, never an uptake
    biomass_stock_tc: float | None
    tier_breakdown_pct: dict[Literal["1", "2", "3"], float]


class FactorUsed(BaseModel):
    value: float
    unit: str
    source_ref: str
    is_placeholder_default: bool


class Step(BaseModel):
    """One number and what to do with the result so far, starting from 1. `file` or `source_ref` says where it is printed."""

    op: Literal["x", "/", "+", "-", "min"]
    name: str
    value: float
    unit: str
    year: int
    file: str | None
    source_ref: str | None
    is_default: bool  # an IPCC default that waits for a national value


class Calculation(BaseModel):
    """How one gas was worked out: quantity = region_activity; x this area's share = activity_value; x factor or rate x gwp100 = tco2e."""

    gas: str
    plant: str | None
    quantity: list[Step] = []  # empty when a file states the amount
    rate: list[Step] = []  # in place of the factor, when it takes several steps
    activity_value: float | None
    activity_unit: str | None
    region_activity: float | None
    shared_by: str | None
    factor: FactorUsed | None  # null when one multiplication does not give the result
    gwp100: float | None
    tco2e: float


class SourceFile(BaseModel):
    source_key: str
    url: str
    licence: str | None
    retrieved_at: datetime


class Component(BaseModel):
    scope: str
    gpc_sector: str
    subsector: str
    tco2e: float
    data_tier: int
    series_methods: list[str]
    is_series_break: bool
    sources: list[str]
    files: list[SourceFile]
    calculations: list[Calculation]


class Exclusion(BaseModel):
    districts: list[str]
    reason: str
    scope: str | None = None
    sector: str | None = None
    subsector: str | None = None
    gas: str | None = None


class Overlap(BaseModel):
    """Emissions that may be in two rows at once. Listed, never subtracted."""

    subsector: str
    up_to_tco2e: float
    reason: str


class Passport(Figures):
    unit: Unit
    run: Run
    components: list[Component]
    exclusions: list[Exclusion]
    possible_overlaps: list[Overlap]


class SeriesNote(BaseModel):
    """Why a line steps, when the reason is the data or a plant and not a policy."""

    kind: Literal["series_break", "assumed_output", "estimated_output", "kiln_opened", "kiln_stopped"]
    year: int
    year_to: int
    scopes: list[str]
    subsectors: list[str]
    plant: str | None


class Part(BaseModel):
    """A slice of one figure: a sector, cement on its own, or a kind of land use."""

    scope: Literal["scope_1", "scope_2", "lulucf"]
    part: str
    tco2e: float
    low: float
    high: float


class MapYear(Figures):
    parts: list[Part]


class TimeSeries(BaseModel):
    unit: Unit
    run: Run
    years: list[Figures]
    notes: list[SeriesNote]


class MapUnit(TimeSeries):
    years: list[MapYear]


class GridFactor(BaseModel):
    year: int
    t_per_mwh: float


class Overview(BaseModel):
    """Every area and year of one run, for the map and the district list."""

    run: Run
    grid_factor: list[GridFactor]
    units: list[MapUnit]


class PointSourceYear(BaseModel):
    year: int
    scope1_tco2e: float
    scope2_tco2e: float
    cement_t: float | None
    data_tier: Literal[1, 2, 3]


class PointSource(BaseModel):
    """A plant or site. One without any figure has a reason and no years; it must never be shown as zero."""

    name: str
    kind: Literal["cement", "lime", "glass", "vehicles", "bricks", "heat", "dump", "compressor", "solar"]
    missing_reason: str | None
    link: str | None  # where its evidence is shown, when it may not be copied here
    legal_name: str | None
    district_code: str
    district_basis: str
    lon: float
    lat: float
    commissioning_year: int | None
    source_ref: str
    years: list[PointSourceYear]
