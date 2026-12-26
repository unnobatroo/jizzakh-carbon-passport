import type { Unit } from "./api";

const round = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });
const tenths = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const significant = new Intl.NumberFormat("ru-RU", { maximumSignificantDigits: 3 });
const fourDigits = new Intl.NumberFormat("ru-RU", { maximumSignificantDigits: 4 });
const minus = (s: string) => s.replace("-", "−");

/** Whole from 100 up, one decimal below. */
export const number = (v: number) => minus((Math.abs(v) >= 100 ? round : tenths).format(v));
/** For factors, which can be very small. */
export const precise = (v: number) => minus(significant.format(v));
/** For the working of a figure: enough digits to multiply it out. */
export const exact = (v: number) => (Math.abs(v) >= 1000 ? whole(v) : minus(fourDigits.format(v)));
export const whole = (v: number) => minus(round.format(v));

/** Four digits at every size, so that a reader can multiply it out. */
export const exactPercent = (share: number) => `${fourDigits.format(100 * share)}%`;

/** Tonnes in the unit a person would say. */
export function mass(tonnes: number): string {
  const size = Math.abs(tonnes);
  if (size >= 1e6) return `${precise(tonnes / 1e6)}\u00a0млн\u00a0т`;
  if (size >= 1000) return `${number(tonnes / 1000)}\u00a0тыс.\u00a0т`;
  return `${whole(tonnes)}\u00a0т`;
}
export const percent = (share: number) => (share > 0 && share < 0.001 ? "меньше 0,1%" : `${(share < 0.1 ? tenths : round).format(100 * share)}%`);
export const change = (tonnes: number) => `${tonnes > 0 ? "+" : ""}${mass(tonnes)}`;

/** «Зафарабадский район», «Джизак», «Джизакская область». */
export const areaName = ({ name_ru, name_en }: Unit) => (name_ru ?? name_en).replace(/\s+/g, " ").replace("Город ", "");
/** For the map, where «район» goes without saying. */
export const shortName = (unit: Unit) => areaName(unit).replace(" район", "");
