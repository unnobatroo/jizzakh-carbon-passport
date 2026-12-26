/** The two maps that the calculation reads, laid over the satellite picture by etl/ground_tiles.py. */
import { Layers2, type LucideIcon, Trees } from "lucide-react";
import colours from "./ground.json";
import { t } from "./lang";

export type Ground = { key: "land" | "forest"; icon: LucideIcon; title: string; source: string; legend: [colour: string, name: string][] };
const { land, forest } = colours;
export const GROUNDS: Ground[] = [
  {
    key: "land", icon: Layers2, title: t("Земной покров", "Land cover"), source: t("Esri и Impact Observatory, 2025", "Esri and Impact Observatory, 2025"),
    legend: [[land.crop, t("посевы", "crops")], [land.grass, t("пастбища", "pasture")], [land.tree, t("деревья", "trees")], [land.built, t("застройка", "built-up")], [land.bare, t("голая земля", "bare ground")], [land.water, t("вода", "water")], [land.wetland, t("камыши", "reeds")]],
  },
  {
    key: "forest", icon: Trees, title: t("Лес и потери", "Forest and losses"), source: t("Hansen и ESA WorldCover, 2000–2025", "Hansen and ESA WorldCover, 2000–2025"),
    legend: [[forest.standing, t("лес в расчёте", "forest in the calculation")], [forest.lost, t("потерян с 2001 года", "lost since 2001")]],
  },
];
