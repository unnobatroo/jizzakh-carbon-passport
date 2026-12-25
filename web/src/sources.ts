/** Who stands behind each stored source file, and plain names for what they measure. */
import { ChartColumn, Factory, FileText, type LucideIcon, Map as MapIcon, Satellite } from "lucide-react";
import type { SourceFile } from "./api";
import { sentence } from "./format";

export type Publisher = { short: string; name: string; icon: LucideIcon; link?: string };
const PUBLISHERS: [prefix: string, Publisher][] = [
  ["siat_", { short: "SIAT", name: "SIAT, Uzbekistan's official statistics", icon: ChartColumn }],
  ["national_inventory", { short: "National inventory", name: "Uzbekistan's greenhouse gas inventory, 1990 to 2022", icon: FileText }],
  ["cement_survey", { short: "Cement survey", name: "CERR and UNDP survey of cement plants, 2025", icon: Factory }],
  ["cement_kiln", { short: "Satellite images", name: "Landsat and Sentinel-2 images of the kilns", icon: Satellite, link: "https://planetarycomputer.microsoft.com/" }],
  ["forest", { short: "Forest maps", name: "Hansen forest change and ESA WorldCover", icon: MapIcon, link: "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html" }],
];
export const publisher = (file: SourceFile) => {
  const found = PUBLISHERS.find(([prefix]) => file.source_key.startsWith(prefix))?.[1];
  return { short: file.source_key, name: file.source_key, icon: FileText, ...found, link: found?.link ?? file.url };
};

const NAMES: Record<string, string> = {
  natural_gas: "Natural gas burned",
  gas_distribution_leaks: "Leaks from gas pipes",
  lpg: "Bottled gas",
  road: "Road vehicles",
  fertiliser: "Nitrogen fertiliser",
  household_landfill: "Household landfill",
  forest: "Juniper forest",
  annual_cropland: "Annual crops",
  grid_electricity: "Grid electricity, all other users",
  cement_process: "CO₂ from limestone",
  cement_fuel: "Kiln fuel",
  cement_electricity: "Electricity",
  cement_jizzakh_cement_mcj: "Jizzakh Cement MCJ, an unconfirmed entry",
  cement_dal_teknik_zomin: "Dal Teknik Zomin cement works",
  lime_glass_bricks: "Lime, glass and bricks",
  poultry_pigs_donkeys: "Poultry, pigs and donkeys",
};
const MANURE = { enteric: "digestion", manure_on_soils: "manure on soils", manure: "stored manure" };
/** enteric_dairy_cattle becomes "Dairy cattle: digestion". */
export function componentName(subsector: string): string {
  const [, kind, animal] = subsector.match(/^(enteric|manure_on_soils|manure)_(.+)$/) ?? [];
  if (kind && animal) return `${sentence(animal.replaceAll("_", " "))}: ${MANURE[kind as keyof typeof MANURE]}`;
  return NAMES[subsector] ?? sentence(subsector.replaceAll("_", " "));
}

export const TIERS = {
  1: { word: "Estimated", about: "Tier 1: worked out from open statistics, not measured here." },
  2: { word: "Surveyed", about: "Tier 2: from a plant survey, meters or satellites." },
  3: { word: "Reported", about: "Tier 3: from a verified facility report." },
} as const;

const GASES: Record<string, string> = { CO2: "CO₂", CH4: "CH₄", CH4_fossil: "CH₄, fossil", N2O: "N₂O", CO2e: "CO₂e" };
export const gasName = (gas: string) => GASES[gas] ?? gas;
export const unitName = (unit: string) => unit.replace("mln_m3", "million m³").replace("/yr", " a year").replace("/", " per ");
