// Works out every row of the passports it is given the way the page does, and answers with the tonnes.
import { readFileSync } from "node:fs";
import { rowsOf, tonnesOf } from "../web/src/rows.ts";

const passports = JSON.parse(readFileSync(0, "utf8"));
const twice = (name) => (input) => (input.name === name ? 2 * input.value : input.value);
console.log(JSON.stringify(passports.map((p) => rowsOf(p).map((row) => ({
  subsector: row.component.subsector, scope: row.component.scope, was: row.calculation.tco2e, now: tonnesOf(row), doubled: tonnesOf(row, twice("grid_factor")),
  inputs: [...row.amount, ...row.rate, ...row.warming].map(({ key, name, value, unit, isFixed }) => ({ key, name, value, unit, isFixed })),
})))));
