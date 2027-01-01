/** The two maps that the calculation reads, laid over the satellite picture by etl/ground_tiles.py. */
import {
  Axe,
  Clover,
  Droplet,
  House,
  Layers2,
  Leaf,
  type LucideIcon,
  Mountain,
  TreeDeciduous,
  TreePine,
  Trees,
  Wheat,
} from "lucide-react";
import colours from "./ground.json";
import { t } from "./lang";

export type Ground = {
  key: "land" | "forest";
  icon: LucideIcon;
  title: string;
  source: string;
  legend: [icon: LucideIcon, colour: string, name: string][];
};
const { land, forest } = colours;
export const GROUNDS: Ground[] = [
  {
    key: "land",
    icon: Layers2,
    title: t("Земной покров", "Land cover"),
    source: t("Esri и Impact Observatory, 2025", "Esri and Impact Observatory, 2025"),
    legend: [
      [Wheat, land.crop, t("посевы", "crops")],
      [Clover, land.grass, t("пастбища", "pasture")],
      [TreeDeciduous, land.tree, t("деревья", "trees")],
      [House, land.built, t("застройка", "built-up")],
      [Mountain, land.bare, t("голая земля", "bare ground")],
      [Droplet, land.water, t("вода", "water")],
      [Leaf, land.wetland, t("камыши", "reeds")],
    ],
  },
  {
    key: "forest",
    icon: Trees,
    title: t("Лес и потери", "Forest and losses"),
    source: t("Hansen и ESA WorldCover, 2000–2025", "Hansen and ESA WorldCover, 2000–2025"),
    legend: [
      [TreePine, forest.standing, t("лес в расчёте", "forest in the calculation")],
      [Axe, forest.lost, t("потерян с 2001 года", "lost since 2001")],
    ],
  },
];
