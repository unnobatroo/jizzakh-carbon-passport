/** Types of the API's answers, and how each figure is named, coloured and written. */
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
  biomass_stock_tc: number | null;
  tier_breakdown_pct: Partial<Record<"1" | "2" | "3", number>>;
};
export type Note = {
  kind: "series_break" | "assumed_output" | "estimated_output" | "kiln_opened" | "kiln_stopped";
  year: number;
  year_to: number;
  scopes: Scope[];
  subsectors: string[];
  plant: string | null;
};
export type Run = { version_tag: string; created_at: string; gwp_ar_version: string; is_published: boolean; methodology_notes: string };
export type Unit = { code: string; unit_type: string; name_en: string; name_uz: string | null; name_ru: string | null };
export type Area = { unit: Unit; years: Year[]; notes: Note[] };
export type Overview = { run: Run; units: Area[] };
export type Component = {
  scope: Scope;
  gpc_sector: string;
  subsector: string;
  tco2e: number;
  data_tier: 1 | 2 | 3;
  is_series_break: boolean;
  sources: string[];
};
export type Exclusion = { districts: string[]; reason: string; subsector: string | null; sector: string | null };
export type Passport = Year & { unit: Unit; run: Run; components: Component[]; exclusions: Exclusion[]; possible_overlaps: { subsector: string; up_to_tco2e: number; reason: string }[] };
export type Plant = {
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

export const REGION = "1708";

// ColorBrewer (Apache-2.0): each ramp is safe for the common forms of colour blindness.
const ORANGE = ["#fef0d9", "#fdd49e", "#fdbb84", "#fc8d59", "#e34a33", "#b30000"];
const PURPLE = ["#edf8fb", "#bfd3e6", "#9ebcda", "#8c96c6", "#8856a7", "#810f7c"];
const TEAL_TO_BROWN = ["#01665e", "#35978f", "#80cdc1", "#c7eae5", "#f6e8c3", "#dfc27d", "#bf812d", "#8c510a"];

export type LayerId = "scope1" | "scope2" | "land" | "net" | "person";
export type Layer = {
  id: LayerId;
  name: string;
  hint: string;
  unit: string;
  /** Which observations a note must touch to matter for this line. */
  scopes: Scope[];
  colours: string[];
  /** Set by hand where one district would stretch the scale and hide the rest. */
  limits?: number[];
  figure: (y: Year) => Figure;
};

const inKt = (f: Figure): Figure => ({
  value: f.value === null ? null : f.value / 1000,
  low: f.low === null ? null : f.low / 1000,
  high: f.high === null ? null : f.high / 1000,
});

/** The population count is taken as exact, so the range is Scope 1's own. */
const perPerson = (y: Year): Figure => {
  const { value, low, high } = y.gross_scope1_tco2e;
  const each = y.tco2e_per_capita;
  if (each === null || !value) return { value: each, low: null, high: null };
  return { value: each, low: low === null ? null : (each * low) / value, high: high === null ? null : (each * high) / value };
};

export const LAYERS: Layer[] = [
  { id: "scope1", name: "Scope 1", hint: "Emitted inside the district", unit: "kt CO₂e", scopes: ["scope_1"], colours: ORANGE, figure: (y) => inKt(y.gross_scope1_tco2e) },
  { id: "scope2", name: "Scope 2", hint: "From grid electricity used, counted apart", unit: "kt CO₂e", scopes: ["scope_2"], colours: PURPLE, figure: (y) => inKt(y.gross_scope2_tco2e) },
  { id: "land", name: "Land use", hint: "Trees growing or cleared", unit: "kt CO₂e", scopes: ["lulucf"], colours: TEAL_TO_BROWN, figure: (y) => inKt(y.lulucf_net_flux_tco2e) },
  { id: "net", name: "Net balance", hint: "Scope 1 plus land use", unit: "kt CO₂e", scopes: ["scope_1", "lulucf"], colours: TEAL_TO_BROWN, figure: (y) => inKt(y.net_territorial_tco2e) },
  { id: "person", name: "Scope 1 / person", hint: "Not net, and without Scope 2", unit: "t CO₂e", scopes: ["scope_1"], colours: ORANGE, limits: [2, 2.5, 3, 3.5, 10], figure: perPerson },
];
export const isDiverging = (l: Layer) => l.colours === TEAL_TO_BROWN;

/** Class limits from all districts and years together, so a colour means the same in every year. */
export function classLimits(layer: Layer, areas: Area[]): number[] {
  if (layer.limits) return layer.limits;
  const size = areas
    .filter((a) => a.unit.code !== REGION)
    .flatMap((a) => a.years.map((y) => Math.abs(layer.figure(y).value ?? 0)))
    .sort((a, b) => a - b);
  const parts = isDiverging(layer) ? 4 : layer.colours.length;
  // Equal ratios, not equal counts: a few districts emit far more than the rest and should not share their colour.
  const [low, high] = [size[Math.floor(size.length / 4)]! || size.find((v) => v > 0)!, size.at(-1)!];
  const limits = [];
  for (let i = 1; i < parts; i++) limits.push(Number((low * (high / low) ** (i / parts)).toPrecision(2)));
  return isDiverging(layer) ? [...limits.map((x) => -x).reverse(), 0, ...limits] : limits;
}

/** Whether white text reads better on a fill. */
export function isDark(hex: string): boolean {
  const [r, g, b] = [1, 3, 5].map((i) => Number.parseInt(hex.slice(i, i + 2), 16));
  return 0.299 * r! + 0.587 * g! + 0.114 * b! < 115;
}

export const colourOf = (value: number, limits: number[], colours: string[]) => colours[limits.filter((x) => value >= x).length]!;

const format = (digits: number) => new Intl.NumberFormat("en-GB", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const [whole, tenths] = [format(0), format(1)];
/** Whole numbers from 100 up, one decimal below. A true minus sign keeps columns aligned. */
export const number = (v: number | null) =>
  v === null ? "no data" : (Math.abs(v) >= 100 ? whole : tenths).format(v).replace("-", "−").replace(/^−0\.0$/, "0.0");
export const range = (f: Figure) => (f.low === null || f.high === null ? "" : `${number(f.low)} to ${number(f.high)}`);

export const SECTORS: Record<string, string> = {
  stationary_energy: "Energy in buildings and industry",
  transportation: "Transport",
  waste: "Waste",
  ippu: "Industrial processes",
  afolu: "Farming and land",
};
const NAMES: Record<string, string> = {
  natural_gas: "Natural gas burned",
  lpg: "Bottled gas (LPG)",
  lime_glass_bricks: "Lime, glass and bricks",
  poultry_pigs_donkeys: "Poultry, pigs and donkeys",
  industry_other_than_cement: "Industry other than cement",
  cement_process: "Cement: CO₂ from limestone",
  cement_fuel: "Cement: kiln fuel",
  cement_electricity: "Cement: electricity",
  grid_electricity: "Grid electricity, all other users",
  road: "Road vehicles",
  fertiliser: "Nitrogen fertiliser",
  cement_jizzakh_cement_mcj: "Jizzakh Cement MCJ, an unconfirmed entry",
  cement_dal_teknik_zomin: "Dal Teknik Zomin cement works",
};
/** enteric_dairy_cattle becomes "Dairy cattle: digestion". */
export function sourceName(subsector: string): string {
  const animal = subsector.match(/^(enteric|manure_on_soils|manure)_(.+)$/);
  if (animal) {
    const what = { enteric: "digestion", manure_on_soils: "manure on soils", manure: "stored manure" }[animal[1]!];
    return `${capital(animal[2]!)}: ${what}`;
  }
  return NAMES[subsector] ?? capital(subsector);
}
const capital = (s: string) => (s[0]!.toUpperCase() + s.slice(1)).replaceAll("_", " ");

export const TIERS = {
  1: "Estimated from open data",
  2: "From a plant survey, meters or satellites",
  3: "Verified facility report",
} as const;

/** Where the step falls on the year axis, and what to tell the reader. */
export function describe(note: Note, plants: Plant[]): { from: number; to: number | null; when: string; text: string } {
  const at = note.year - 0.5;
  switch (note.kind) {
    case "assumed_output": {
      const cement = plants.find((p) => p.name === note.plant)?.years.find((y) => y.year === note.year)?.cement_t;
      return {
        from: note.year,
        to: note.year_to + 0.5,
        when: `${note.year}–${note.year_to}`,
        text: `Output of ${note.plant} is an assumed flat average${cement ? `, ${number(cement / 1000)} kt of cement a year` : ""}. No records were found, so do not read the flat line, or the step after it, as a trend.`,
      };
    }
    case "estimated_output":
      return {
        from: note.year - 0.5,
        to: note.year_to + 0.5,
        when: `${note.year}–${note.year_to}`,
        text: `Output of ${note.plant} is estimated from national cement output, back from its ${note.year_to + 1} survey. The yearly changes are not the plant's own record.`,
      };
    case "kiln_opened":
      return { from: at, to: null, when: `${note.year}`, text: `${note.plant} opens.` };
    case "kiln_stopped":
      return { from: at - 1, to: note.year, when: `${note.year - 1}–${note.year}`, text: `The kiln at ${note.plant} ran for part of ${note.year - 1} and not at all in ${note.year}, when the plant only ground cement. One plant changed, not a policy.` };
    case "series_break":
      return note.subsectors.includes("cement_fuel")
        ? { from: at, to: null, when: `${note.year}`, text: `${note.plant} changes its kiln fuel, dated from satellite images.` }
        : { from: at, to: null, when: `${note.year}`, text: "The official regional cattle count falls 17% in one year, most likely because of the census recount. Not a real drop in emissions as far as we know." };
  }
}
