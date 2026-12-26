/** Turns calculations into short equations: how much there is, times what one unit gives, equals the emissions. */
import type { Calculation, Component } from "./api";
import { mass, number, precise, whole } from "./format";
import { animalName, componentName, plantName, processName } from "./words";

export type Item = { component: Component; calculation: Calculation; label: string };
export type Group = { name: string; items: Item[]; tco2e: number; amount: number; unit: string };

const HEAT = "heat_content";
export const heatOf = (c: Calculation) => c.quantity.find((s) => s.name === HEAT);
export const withoutHeat = (c: Calculation) => c.quantity.filter((s) => s.name !== HEAT);
/** Fuel is counted as heat, but people know it in the unit it is sold in. */
export const inSoldUnits = (c: Calculation, activity: number) => activity / (heatOf(c)?.value ?? 1);

/** Everything that rests on the same count goes in one row: a cow's digestion and its manure, a kiln's stone and its fuel. */
export function groupsOf(components: Component[]): Group[] {
  const items = components.flatMap((component) => component.calculations.filter((c) => c.tco2e !== 0).map((calculation) => ({ component, calculation, label: processName(component.subsector) })));
  const name = ({ component: { subsector }, calculation: { plant } }: Item) => (plant ? plantName(plant) : (animalName(subsector) ?? componentName(subsector)));
  return [...Map.groupBy(items, name)].map(([name, items]) => {
    const { calculation } = items[0]!;
    const unit = heatOf(calculation) ? withoutHeat(calculation)[0]!.unit : calculation.activity_unit!;
    return { name, items, unit, tco2e: items.reduce((sum, i) => sum + i.calculation.tco2e, 0), amount: inSoldUnits(calculation, calculation.activity_value!) };
  }).sort((a, b) => Math.abs(b.tco2e) - Math.abs(a.tco2e));
}

type Unit = { amount: string; per: string; one: string; scale?: number; size?: number };
/** `scale` turns the stored unit into the one shown, `size` is how many of the small unit it holds. */
const UNITS: Record<string, Unit> = {
  mln_m3: { amount: "млн м³", per: "/м³", one: "один кубометр", size: 1e6 },
  MWh: { amount: "млн кВт·ч", per: "/кВт·ч", one: "один киловатт-час", scale: 1e-3, size: 1e3 },
  t: { amount: "т", per: "/т", one: "одну тонну" },
  "t N": { amount: "т азота", per: "/т", one: "одну тонну азота" },
  "t cement": { amount: "т цемента", per: "/т", one: "одну тонну цемента" },
  ha: { amount: "га", per: "/га", one: "один гектар" },
  people: { amount: "чел.", per: "", one: "одного жителя" },
  "private cars": { amount: "машин", per: "", one: "одну легковую машину" },
  head: { amount: "голов", per: "", one: "одну голову" },
};
export const unitOf = (unit: string) => UNITS[unit]!;

export function amountOf(value: number, unit: string): [figure: string, unit: string] {
  const { amount, scale = 1 } = unitOf(unit);
  const shown = value * scale;
  return shown >= 1e6 ? [`${precise(shown / 1e6)}\u00a0млн`, amount] : [shown >= 1000 ? whole(shown) : number(shown), amount];
}

/** Tonnes from one unit, in the size a person would say. */
export function perOne(tonnes: number, unit: string): string {
  const each = Math.abs(tonnes) / (unitOf(unit).size ?? 1);
  if (each >= 1000) return mass(each);
  if (each >= 1) return `${precise(each)}\u00a0т`;
  if (each >= 1e-4) return `${precise(each * 1e3)}\u00a0кг`;
  return `${precise(each * 1e6)}\u00a0г`;
}
