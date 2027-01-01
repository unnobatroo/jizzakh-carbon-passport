/** What emissions are made of, and what the map can show. Each colour means one thing everywhere, and is a hex value because MapLibre cannot read CSS variables. */
import { jade, violet } from "@radix-ui/colors";
import { Car, Factory, Flame, type LucideIcon, Sprout, Trash2, TreePine, Trees, Zap } from "lucide-react";
import type { AreaYear, Component, Scope } from "./api";
import { t } from "./lang";

type Part = { name: string; icon: LucideIcon; colour: string; ink: string };
/** Colours people already link to the thing: concrete, hide and soil, flame, tail lights, waste water. Green is kept for what takes carbon up.
 *  Any two of the first five stay apart for colour-blind readers (OKLab ΔE 11 or more). `colour` fills areas, `ink` is the same hue dark enough for an icon on white. In the order the year columns are stacked. */
export const PARTS: Record<string, Part> = {
  cement: { name: t("Цемент", "Cement"), icon: Factory, colour: "#3a3f47", ink: "#3a3f47" },
  afolu: { name: t("Скот и поля", "Livestock and fields"), icon: Sprout, colour: "#c98a4b", ink: "#8a5a2b" },
  stationary_energy: { name: t("Газ", "Gas"), icon: Flame, colour: "#fcb92f", ink: "#9a6700" },
  transportation: { name: t("Транспорт", "Transport"), icon: Car, colour: "#cc3a57", ink: "#a92c47" },
  waste: { name: t("Отходы и стоки", "Waste and wastewater"), icon: Trash2, colour: "#3f97b0", ink: "#26718a" },
  grid_electricity: {
    name: t("Остальные потребители", "Other users"),
    icon: Zap,
    colour: violet.violet9,
    ink: violet.violet11,
  },
  orchards: { name: t("Сады", "Orchards"), icon: Trees, colour: jade.jade9, ink: jade.jade11 },
  forest: { name: t("Арчовый лес", "Juniper forest"), icon: TreePine, colour: jade.jade11, ink: jade.jade11 },
};
const ORDER = Object.keys(PARTS);

export const partsOf = (year: AreaYear, scope: Scope) =>
  year.parts.filter((p) => p.scope === scope).sort((a, b) => ORDER.indexOf(a.part) - ORDER.indexOf(b.part));
export const biggestFirst = (year: AreaYear, scope: Scope) =>
  partsOf(year, scope).sort((a, b) => Math.abs(b.tco2e) - Math.abs(a.tco2e));

/** The part a component belongs to; the same rule as PARTS in the API. */
export const partOf = (c: Component) =>
  c.subsector.startsWith("cement") ? "cement" : c.scope === "scope_1" ? c.gpc_sector : c.subsector;

/** One thing the map can show: a figure per district. */
export type Metric = {
  key: string;
  icon: LucideIcon;
  title: string;
  colour: string;
  value: (y: AreaYear) => number;
  label: (v: number) => string;
};
