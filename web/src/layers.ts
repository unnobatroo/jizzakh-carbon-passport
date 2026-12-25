/** The five figures a reader can choose, and the parts they are made of. */
import { Car, Factory, Flame, type LucideIcon, Sprout, Trash2, TreePine, Trees, Zap } from "lucide-react";
import type { AreaYear, Figure, Scope, Year } from "./api";

export type LayerId = "scope1" | "scope2" | "land" | "net" | "person";
export type Layer = {
  id: LayerId;
  name: string;
  about: string;
  unit: string;
  scopes: Scope[];
  figure: (y: Year) => Figure;
};

const scale = ({ value, low, high }: Figure, by: number): Figure => ({
  value: value === null ? null : value * by,
  low: low === null ? null : low * by,
  high: high === null ? null : high * by,
});
const KT = 1 / 1000;

/** The population count is taken as exact, so the range is Scope 1's own. */
const perPerson = ({ gross_scope1_tco2e: scope1, tco2e_per_capita: each }: Year): Figure =>
  each === null || !scope1.value ? { value: each, low: null, high: null } : scale(scope1, each / scope1.value);

export const LAYERS: Layer[] = [
  { id: "scope1", name: "Scope 1", unit: "kt CO₂e", scopes: ["scope_1"], figure: (y) => scale(y.gross_scope1_tco2e, KT), about: "Gases released inside the area: burning gas, driving, farming, waste and cement." },
  { id: "scope2", name: "Scope 2", unit: "kt CO₂e", scopes: ["scope_2"], figure: (y) => scale(y.gross_scope2_tco2e, KT), about: "Grid electricity the area uses, wherever it was generated. Kept apart: never added to Scope 1 or to the net balance." },
  { id: "land", name: "Land use", unit: "kt CO₂e", scopes: ["lulucf"], figure: (y) => scale(y.lulucf_net_flux_tco2e, KT), about: "Trees growing take up CO₂ (minus). Cleared trees release it (plus). Annual crops count as zero: they release after harvest what they took up." },
  { id: "net", name: "Net balance", unit: "kt CO₂e", scopes: ["scope_1", "lulucf"], figure: (y) => scale(y.net_territorial_tco2e, KT), about: "Scope 1 plus land use. Scope 2 is not in it." },
  { id: "person", name: "Scope 1 / person", unit: "t CO₂e", scopes: ["scope_1"], figure: perPerson, about: "Scope 1 divided by residents. Not net, and without Scope 2. A cement plant makes a small district look high." },
];

type Part = { name: string; icon: LucideIcon; colour: string };
/** In the order they are drawn. Each colour means one thing everywhere. */
export const PARTS: Record<string, Part> = {
  cement: { name: "Cement", icon: Factory, colour: "var(--sand-12)" },
  afolu: { name: "Farming", icon: Sprout, colour: "var(--grass-9)" },
  stationary_energy: { name: "Gas use", icon: Flame, colour: "var(--amber-9)" },
  transportation: { name: "Transport", icon: Car, colour: "var(--blue-9)" },
  waste: { name: "Waste", icon: Trash2, colour: "var(--pink-8)" },
  grid_electricity: { name: "Other electricity", icon: Zap, colour: "var(--violet-9)" },
  orchards: { name: "Orchards", icon: Trees, colour: "var(--jade-9)" },
  forest: { name: "Juniper forest", icon: TreePine, colour: "var(--jade-11)" },
};
const ORDER = Object.keys(PARTS);

export const slices = (year: AreaYear, layer: Layer) =>
  year.parts.filter((p) => layer.scopes.includes(p.scope)).sort((a, b) => ORDER.indexOf(a.part) - ORDER.indexOf(b.part));

/** The part a component belongs to; the same rule as PARTS in the API. */
export const partOf = (c: { scope: Scope; gpc_sector: string; subsector: string }) =>
  c.subsector.startsWith("cement") ? "cement" : c.scope === "scope_1" ? c.gpc_sector : c.subsector;
