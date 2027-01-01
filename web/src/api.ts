/** What the API answers, and how to ask it. */
import type { FeatureCollection, MultiPolygon } from "geojson";

export type Figure = { value: number | null; low: number | null; high: number | null };
export type Scope = "scope_1" | "scope_2" | "lulucf";

export type Year = {
  year: number;
  gross_scope1_tco2e: Figure;
  gross_scope2_tco2e: Figure;
  lulucf_net_flux_tco2e: Figure;
  net_territorial_tco2e: Figure;
  removals_share_of_gross_pct: number | null;
  tco2e_per_capita: number | null;
  tco2e_per_km2: number | null;
  vegetation_cover_pct: number | null;
  ndvi_p90: number | null;
  biomass_stock_tc: number | null;
  tier_breakdown_pct: Partial<Record<"1" | "2" | "3", number>>;
};
/** A slice of one figure: a sector, cement on its own, or a kind of land use. */
export type Slice = { scope: Scope; part: string; tco2e: number; low: number | null; high: number | null };
export type Note = {
  kind: "series_break" | "assumed_output" | "estimated_output" | "kiln_opened" | "kiln_stopped";
  year: number;
  year_to: number;
  scopes: Scope[];
  subsectors: string[];
  plant: string | null;
};
export type Run = {
  version_tag: string;
  created_at: string;
  gwp_ar_version: string;
  is_published: boolean;
  methodology_notes: string;
};
export type Unit = { code: string; unit_type: string; name_en: string; name_uz: string | null; name_ru: string | null };
export type AreaYear = Year & { parts: Slice[] };
export type Area = { unit: Unit; years: AreaYear[]; notes: Note[] };
export type GridFactor = { year: number; t_per_mwh: number };
export type Overview = { run: Run; units: Area[]; grid_factor: GridFactor[] };
/** One number and what to do with the result so far, starting from 1. */
export type Step = {
  op: "x" | "/" | "+" | "-" | "min";
  name: string;
  value: number;
  unit: string;
  year: number;
  file: string | null;
  source_ref: string | null;
  is_default: boolean;
};
export type Calculation = {
  gas: string;
  plant: string | null;
  /** How the regional amount is made. Empty when a file states it. */
  quantity: Step[];
  /** In place of the factor, when it takes several steps. */
  rate: Step[];
  activity_value: number | null;
  activity_unit: string | null;
  region_activity: number | null;
  shared_by: string | null;
  /** Null when `rate` takes its place, or the source prints the tonnes. */
  factor: { value: number; unit: string; source_ref: string; is_placeholder_default: boolean } | null;
  gwp100: number | null;
  tco2e: number;
};
export type SourceFile = { source_key: string; url: string; licence: string | null; retrieved_at: string };
export type Component = {
  scope: Scope;
  gpc_sector: string;
  subsector: string;
  tco2e: number;
  data_tier: 1 | 2 | 3;
  is_series_break: boolean;
  sources: string[];
  files: SourceFile[];
  calculations: Calculation[];
};
export type Exclusion = { districts: string[]; reason: string; subsector: string | null; sector: string | null };
export type Passport = Year & {
  unit: Unit;
  run: Run;
  components: Component[];
  exclusions: Exclusion[];
  possible_overlaps: { subsector: string; up_to_tco2e: number; reason: string }[];
};
export type SiteKind = "cement" | "lime" | "glass" | "vehicles" | "bricks" | "dump" | "solar" | "heat" | "compressor";
export type Plant = {
  kind: SiteKind;
  /** Why there is no figure. Then `years` is empty. */
  missing_reason: string | null;
  link: string | null;
  name: string;
  legal_name: string | null;
  district_code: string;
  lon: number;
  lat: number;
  commissioning_year: number | null;
  years: { year: number; scope1_tco2e: number; scope2_tco2e: number; cement_t: number | null; data_tier: 1 | 2 | 3 }[];
};
export type Districts = FeatureCollection<MultiPolygon, { code: string; name_en: string; lon: number; lat: number }>;

declare global {
  interface Window {
    /** A page saved with its data inside: answers by path. */
    SNAPSHOT?: Record<string, unknown>;
  }
}

export async function get<T>(path: string): Promise<T> {
  const saved = window.SNAPSHOT?.[path];
  if (saved) return saved as T;
  const response = await fetch(`/api/v1${path}`);
  if (!response.ok) throw new Error(`The server answered ${response.status} for ${path}`);
  return response.json() as Promise<T>;
}

/** Everything the pages need before a passport is opened. */
export type Inventory = { run: Run; areas: Area[]; districts: Districts; plants: Plant[]; grid: GridFactor[] };

export async function loadInventory(): Promise<Inventory> {
  const [overview, districts, plants] = await Promise.all([
    get<Overview>("/passports"),
    get<Districts>("/layers/geojson"),
    get<Plant[]>("/point-sources"),
  ]);
  return { run: overview.run, areas: overview.units, districts, plants, grid: overview.grid_factor };
}

export const REGION = "1708";

/** The figures of one area in one year. Every area has every year of the run. */
export const yearOf = ({ years }: Area, year: number) => years.find((y) => y.year === year)!;
