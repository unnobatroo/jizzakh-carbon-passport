/** The figures the map can show, in the order of its list. */
import { tomato } from "@radix-ui/colors";
import { Cloud, TreePine, User, Zap } from "lucide-react";
import type { AreaYear } from "./api";
import { mass, number } from "./format";
import { type Metric, PARTS } from "./parts";
import { t } from "./lang";

export const EMITTED = tomato.tomato9;
const partMetric = (part: string): Metric => ({
  key: part,
  icon: PARTS[part]!.icon,
  title: PARTS[part]!.name,
  colour: PARTS[part]!.colour,
  label: mass,
  value: (y: AreaYear) => y.parts.find((p) => p.scope === "scope_1" && p.part === part)?.tco2e ?? 0,
});
export const METRICS: Metric[] = [
  {
    key: "total",
    icon: Cloud,
    title: t("Все выбросы", "All emissions"),
    colour: EMITTED,
    value: (y) => y.gross_scope1_tco2e.value ?? 0,
    label: mass,
  },
  {
    key: "person",
    icon: User,
    title: t("На жителя", "Per person"),
    colour: EMITTED,
    value: (y) => y.tco2e_per_capita ?? 0,
    label: (v) => `${number(v)}\u00a0${t("т", "t")}`,
  },
  ...["afolu", "stationary_energy", "cement", "transportation", "waste"].map(partMetric),
  {
    key: "electricity",
    icon: Zap,
    title: t("Электричество", "Electricity"),
    colour: PARTS.grid_electricity!.colour,
    value: (y) => y.gross_scope2_tco2e.value ?? 0,
    label: mass,
  },
  {
    key: "trees",
    icon: TreePine,
    title: t("Поглощение", "Uptake"),
    colour: PARTS.orchards!.colour,
    value: (y) => -(y.lulucf_net_flux_tco2e.value ?? 0),
    label: mass,
  },
];
