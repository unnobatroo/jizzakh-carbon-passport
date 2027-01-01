/** The arithmetic of the page where a reader changes the numbers. It has no wording, so that a test can run it on its own. */
import type { Calculation, Component, Passport, Step } from "./api";

/** One number of a row. Numbers with the same key are the same number, so changing one changes all of them. */
export type Input = Step & { key: string; kind: "step" | "count" | "factor" | "warming"; isFixed: boolean };
export type Row = { component: Component; calculation: Calculation; amount: Input[]; rate: Input[]; warming: Input[]; share: number };

/** Constants, and numbers that follow from other rows or bring in another one (lost forest frees its carbon): changing one alone would mislead. */
const FIXED = new Set(["n_to_n2o", "carbon_to_co2", "kiln_gas", "plant_electricity", "forest_lost", "carbon_released"]);
/** Counts that some rows state as a step and others take as they stand. */
const COUNTED = new Set(["cows", "surveyed_cement", "residents"]);
/** The names that the plants' rows use for the same factors. */
const FACTORS: Record<string, string> = { "grid_electricity CO2": "grid_factor", "natural_gas CO2": "gas_factor" };

const step = (s: Step): Input => ({ ...s, kind: "step", key: COUNTED.has(s.name) ? `${s.unit} ${s.value}` : `${s.name} ${s.value}`, isFixed: FIXED.has(s.name) });
const given = (kind: Input["kind"], name: string, value: number, unit: string, year: number): Input => ({
  op: "x", name, value, unit, year, file: null, source_ref: null, is_default: false, kind, key: kind === "count" ? `${unit} ${value}` : `${name} ${value}`, isFixed: false,
});

/** The survey states a plant's electricity as a total, so its cement is multiplied in and divided out again: changing it would change nothing. */
const fixCancelled = (inputs: Input[], others: Input[]) =>
  inputs.map((i) => (i.name === "surveyed_cement" && others.some((o) => o.key === i.key) ? { ...i, isFixed: true } : i));

function rowOf(component: Component, calculation: Calculation, year: number, isRegion: boolean): Row {
  const { quantity, rate, factor, gas, gwp100, activity_value, activity_unit, region_activity, tco2e } = calculation;
  const isStated = !rate.length && !factor; // the plant's survey states the tonnes
  const isWarming = !isStated && (gwp100 ?? 1) !== 1 && !rate.some((s) => s.unit === "t CO2e");
  const name = `${component.subsector} ${gas}`;
  const rates = rate.length || !factor ? rate.map(step) : [given("factor", FACTORS[name] ?? name, factor.value, factor.unit, year)];
  const counts = isStated ? [given("count", name, tco2e, "t CO2", year)] : quantity.length ? quantity.map(step) : [given("count", name, region_activity || activity_value!, activity_unit!, year)];
  return {
    component,
    calculation,
    amount: fixCancelled(counts, rates),
    rate: fixCancelled(rates, counts),
    warming: isWarming ? [given("warming", `warming ${gas}`, gwp100!, "", year)] : [],
    share: !isStated && region_activity && !isRegion ? activity_value! / region_activity : 1,
  };
}

export const rowsOf = ({ components, year, unit }: Passport): Row[] =>
  components.flatMap((c) => c.calculations.filter((x) => x.tco2e !== 0).map((x) => rowOf(c, x, year, unit.unit_type === "region")));

/** Follows the steps from 1: times, divided by, plus, minus. */
const follow = (steps: Input[], valueOf: (input: Input) => number) =>
  steps.reduce((total, s) => {
    const value = valueOf(s);
    if (s.op === "x") return total * value;
    if (s.op === "/") return value ? total / value : 0;
    if (s.op === "+") return total + value;
    return s.op === "-" ? total - value : Math.min(total, value);
  }, 1);

/** Amount × district's share × factor × warming potential. */
export const tonnesOf = ({ amount, rate, warming, share }: Row, valueOf = (input: Input) => input.value) =>
  follow(amount, valueOf) * share * follow(rate, valueOf) * follow(warming, valueOf);
