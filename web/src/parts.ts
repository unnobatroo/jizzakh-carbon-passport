/** What emissions are made of, and what the map can show. Each colour means one thing everywhere, and is a hex value because MapLibre cannot read CSS variables. */
import { amber, blue, grass, jade, pink, slate, violet } from "@radix-ui/colors";
import { Car, Factory, Flame, type LucideIcon, Sprout, Trash2, TreePine, Trees, Zap } from "lucide-react";
import type { AreaYear, Component, Scope } from "./api";

type Part = { name: string; icon: LucideIcon; colour: string; ink: string; better?: string };
/** `colour` fills areas, `ink` is the same hue dark enough for an icon on white. `better` names the data that would replace the estimate. In the order the year columns are stacked. */
export const PARTS: Record<string, Part> = {
  cement: { name: "Цемент", icon: Factory, colour: slate.slate11, ink: slate.slate11 },
  afolu: { name: "Скот и поля", icon: Sprout, colour: grass.grass9, ink: grass.grass11, better: "поголовье по районам" },
  stationary_energy: { name: "Газ", icon: Flame, colour: amber.amber9, ink: amber.amber11, better: "отпуск газа по районам" },
  transportation: { name: "Транспорт", icon: Car, colour: blue.blue9, ink: blue.blue11, better: "продажи топлива по районам" },
  waste: { name: "Отходы и стоки", icon: Trash2, colour: pink.pink8, ink: pink.pink11, better: "вывоз отходов по районам" },
  grid_electricity: { name: "Остальные потребители", icon: Zap, colour: violet.violet9, ink: violet.violet11, better: "показания счётчиков по районам" },
  orchards: { name: "Сады", icon: Trees, colour: jade.jade9, ink: jade.jade11 },
  forest: { name: "Арчовый лес", icon: TreePine, colour: jade.jade11, ink: jade.jade11 },
};
const ORDER = Object.keys(PARTS);

export const partsOf = (year: AreaYear, scope: Scope) =>
  year.parts.filter((p) => p.scope === scope).sort((a, b) => ORDER.indexOf(a.part) - ORDER.indexOf(b.part));
export const biggestFirst = (year: AreaYear, scope: Scope) => partsOf(year, scope).sort((a, b) => Math.abs(b.tco2e) - Math.abs(a.tco2e));

/** The part a component belongs to; the same rule as PARTS in the API. */
export const partOf = (c: Component) =>
  c.subsector.startsWith("cement") ? "cement" : c.scope === "scope_1" ? c.gpc_sector : c.subsector;

/** One thing the map can show: a figure per district. */
export type Metric = { key: string; icon: LucideIcon; title: string; colour: string; value: (y: AreaYear) => number; label: (v: number) => string };
