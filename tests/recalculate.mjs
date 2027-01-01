// Works out every row of the passports it is given the way the page does, and answers with the tonnes.
import { readFileSync } from "node:fs";
import { limitsOf, rowsOf, tonnesOf } from "../web/src/rows.ts";

const passports = JSON.parse(readFileSync(0, "utf8"));
const twice = (name) => (input) => (input.name === name ? 2 * input.value : input.value);
console.log(JSON.stringify(passports.map((p) => rowsOf(p)).map((rows) => [rows, limitsOf(rows)]).map(([rows, limits]) => rows.map((row) => ({
  subsector: row.component.subsector, scope: row.component.scope, was: row.calculation.tco2e, now: tonnesOf(row), doubled: tonnesOf(row, twice("grid_factor")),
  most: tonnesOf(row, (i) => (i.isFixed ? i.value : limits.get(i.key).max)),
  inputs: [...row.amount, ...row.rate, ...row.warming].map(({ key, name, op, value, unit, isFixed }) => ({ key, name, op, value, unit, isFixed, min: limits.get(key).min, max: limits.get(key).max, over: limits.get(key).over?.value ?? null })),
})))));
