/** What emissions are made of, and what the map can show. Each colour means one thing everywhere. */
import { Car, Factory, Flame, type LucideIcon, Sprout, Trash2, TreePine, Trees, Zap } from "lucide-react";
import type { AreaYear, Component, Scope } from "./api";

type Part = { name: string; about: string; icon: LucideIcon; colour: string; better?: string };
/** `better` names the data that would replace the estimate. In the order the year columns are stacked. */
export const PARTS: Record<string, Part> = {
  cement: { name: "Цемент", about: "известняк и топливо в печи", icon: Factory, colour: "var(--sand-12)" },
  afolu: { name: "Скот и поля", about: "коровы, овцы, навоз, удобрения", icon: Sprout, colour: "var(--grass-9)", better: "поголовье скота по районам" },
  stationary_energy: { name: "Газ", about: "отопление, кухня, предприятия", icon: Flame, colour: "var(--amber-9)", better: "отпуск газа по районам и месяцам" },
  transportation: { name: "Транспорт", about: "автомобили", icon: Car, colour: "var(--blue-9)", better: "продажи топлива и число машин по районам" },
  waste: { name: "Отходы и стоки", about: "свалки и бытовые стоки", icon: Trash2, colour: "var(--pink-8)", better: "вывоз отходов и объём стоков по районам" },
  grid_electricity: { name: "Все остальные потребители", about: "дома, предприятия, насосы, кроме цементных заводов", icon: Zap, colour: "var(--violet-9)", better: "показания счётчиков по районам" },
  orchards: { name: "Сады", about: "молодые посадки набирают древесину", icon: Trees, colour: "var(--jade-9)" },
  forest: { name: "Арчовый лес", about: "растёт медленно", icon: TreePine, colour: "var(--jade-11)" },
};
const ORDER = Object.keys(PARTS);

export const partsOf = (year: AreaYear, scope: Scope) =>
  year.parts.filter((p) => p.scope === scope).sort((a, b) => ORDER.indexOf(a.part) - ORDER.indexOf(b.part));
export const biggestFirst = (year: AreaYear, scope: Scope) => partsOf(year, scope).sort((a, b) => Math.abs(b.tco2e) - Math.abs(a.tco2e));

/** The part a component belongs to; the same rule as PARTS in the API. */
export const partOf = (c: Component) =>
  c.subsector.startsWith("cement") ? "cement" : c.scope === "scope_1" ? c.gpc_sector : c.subsector;

/** One thing the map can show: a circle per district. */
export type Metric = { key: string; title: string; colour: string; value: (y: AreaYear) => number; label: (v: number) => string };
