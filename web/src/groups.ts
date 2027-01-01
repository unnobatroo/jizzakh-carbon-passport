/** Turns calculations into short equations: how much there is, times what one unit gives, equals the emissions. */
import type { Calculation, Component } from "./api";
import { mass, number, precise, whole } from "./format";
import { animalName, componentName, plantName, processName } from "./words";
import { t } from "./lang";

export type Item = { component: Component; calculation: Calculation; label: string };
export type Group = { name: string; items: Item[]; tco2e: number; amount: number; unit: string };

const HEAT = "heat_content";
export const heatOf = (c: Calculation) => c.quantity.find((s) => s.name === HEAT);
export const withoutHeat = (c: Calculation) => c.quantity.filter((s) => s.name !== HEAT);
/** Fuel is counted as heat, but people know it in the unit it is sold in. */
export const inSoldUnits = (c: Calculation, activity: number) => activity / (heatOf(c)?.value ?? 1);

/** Everything that rests on the same count goes in one row: a cow's digestion and its manure, a kiln's stone and its fuel. */
export function groupsOf(components: Component[]): Group[] {
  const items = components.flatMap((component) =>
    component.calculations
      .filter((c) => c.tco2e !== 0)
      .map((calculation) => ({ component, calculation, label: processName(component.subsector) })),
  );
  const name = ({ component: { subsector }, calculation: { plant } }: Item) =>
    plant ? plantName(plant) : (animalName(subsector) ?? componentName(subsector));
  return [...Map.groupBy(items, name)]
    .map(([name, items]) => {
      const { calculation } = items[0]!;
      const unit = heatOf(calculation) ? withoutHeat(calculation)[0]!.unit : calculation.activity_unit!;
      return {
        name,
        items,
        unit,
        tco2e: items.reduce((sum, i) => sum + i.calculation.tco2e, 0),
        amount: inSoldUnits(calculation, calculation.activity_value!),
      };
    })
    .sort((a, b) => Math.abs(b.tco2e) - Math.abs(a.tco2e));
}

type Unit = { amount: string; per: string; one: string; scale?: number; size?: number };
/** `scale` turns the stored unit into the one shown, `size` is how many of the small unit it holds. */
const UNITS: Record<string, Unit> = {
  mln_m3: { amount: t("млн м³", "million m³"), per: t("/м³", "/m³"), one: t("кубометр", "cubic metre"), size: 1e6 },
  TJ: { amount: t("ТДж", "TJ"), per: t("/ТДж", "/TJ"), one: t("тераджоуль", "terajoule") }, // only when a run has no steps to show
  MWh: {
    amount: t("млн кВт·ч", "GWh"),
    per: t("/кВт·ч", "/kWh"),
    one: t("киловатт-час", "kilowatt-hour"),
    scale: 1e-3,
    size: 1e3,
  },
  t: { amount: t("т", "t"), per: t("/т", "/t"), one: t("тонну", "tonne") },
  "t N": { amount: t("т азота", "t of nitrogen"), per: t("/т", "/t"), one: t("тонну азота", "tonne of nitrogen") },
  "t cement": { amount: t("т цемента", "t cement"), per: t("/т", "/t"), one: t("тонну цемента", "tonne of cement") },
  ha: { amount: t("га", "ha"), per: t("/га", "/ha"), one: t("гектар", "hectare") },
  people: { amount: t("чел.", "people"), per: "", one: t("жителя", "person") },
  "private cars": { amount: t("машин", "cars"), per: "", one: t("машину", "car") },
  head: { amount: t("голов", "animals"), per: "", one: t("голову", "animal") },
};
export const unitOf = (unit: string) => UNITS[unit] ?? { amount: unit, per: `/${unit}`, one: unit };

export function amountOf(value: number, unit: string): [figure: string, unit: string] {
  const { amount, scale = 1 } = unitOf(unit);
  const shown = value * scale;
  return shown >= 1e6
    ? [`${precise(shown / 1e6)}\u00a0${t("млн", "million")}`, amount]
    : [shown >= 1000 ? whole(shown) : number(shown), amount];
}

/** Tonnes from one unit, in the size a person would say. */
export function perOne(tonnes: number, unit: string): string {
  const each = Math.abs(tonnes) / (unitOf(unit).size ?? 1);
  if (each >= 1000) return mass(each);
  if (each >= 1) return `${precise(each)}\u00a0${t("т", "t")}`;
  if (each >= 1e-4) return `${precise(each * 1e3)}\u00a0${t("кг", "kg")}`;
  return `${precise(each * 1e6)}\u00a0${t("г", "g")}`;
}
