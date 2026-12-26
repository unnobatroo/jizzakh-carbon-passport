import type { Figure, Unit } from "./api";

const round = new Intl.NumberFormat("ru-RU", { maximumFractionDigits: 0 });
const tenths = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const hundredths = new Intl.NumberFormat("ru-RU", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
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
/** «5,73–7,23 млн т»: the unit once, unless the two ends need different ones. */
export function range({ low, high }: Figure): string {
  if (low === null || high === null) return "нет";
  const [from, to] = [low, high].map((v) => (Math.abs(v) >= 1e6 ? `${hundredths.format(v / 1e6)}\u00a0млн\u00a0т` : mass(v))) as [string, string];
  const unit = to.slice(to.indexOf("\u00a0"));
  return `${from.endsWith(unit) ? from.slice(0, -unit.length) : from}–${to}`;
}
export const percent = (share: number) => (share > 0 && share < 0.001 ? "<0,1%" : `${(share < 0.1 ? tenths : round).format(100 * share)}%`);
export const people = (v: number) => (v >= 1e6 ? `${precise(v / 1e6)}\u00a0млн жителей` : `${whole(v / 1000)}\u00a0тыс. жителей`);
export const change = (tonnes: number) => `${tonnes > 0 ? "+" : ""}${mass(tonnes)}`;

/** «Зафарабадский район», «Джизак», «Джизакская область». */
export const areaName = ({ name_ru, name_en }: Unit) => (name_ru ?? name_en).replace(/\s+/g, " ").replace("Город ", "");
/** For the map, where «район» goes without saying. */
export const shortName = (unit: Unit) => areaName(unit).replace(" район", "");
