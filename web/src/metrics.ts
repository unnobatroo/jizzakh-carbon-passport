/** The figures the map can show. */
import { jade, tomato, violet } from "@radix-ui/colors";
import type { AreaYear } from "./api";
import { mass, number } from "./format";
import { type Metric, PARTS } from "./parts";

export const EMITTED = tomato.tomato9;
export const TOTAL: Metric = { key: "total", title: "Прямые выбросы", colour: EMITTED, value: (y) => y.gross_scope1_tco2e.value ?? 0, label: mass };
export const PER_PERSON: Metric = { key: "person", title: "Прямые выбросы на жителя", colour: EMITTED, value: (y) => y.tco2e_per_capita ?? 0, label: (v) => `${number(v)} т` };
export const ELECTRICITY: Metric = { key: "electricity", title: "Выбросы от электроэнергии", colour: violet.violet9, value: (y) => y.gross_scope2_tco2e.value ?? 0, label: mass };
export const TREES: Metric = { key: "trees", title: "Поглотили деревья", colour: jade.jade9, value: (y) => -(y.lulucf_net_flux_tco2e.value ?? 0), label: mass };
export const partMetric = (part: string): Metric => ({
  key: part, title: PARTS[part]!.name, colour: PARTS[part]!.colour, label: mass,
  value: (y: AreaYear) => y.parts.find((p) => p.scope === "scope_1" && p.part === part)?.tco2e ?? 0,
});
