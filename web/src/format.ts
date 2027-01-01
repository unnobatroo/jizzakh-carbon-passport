import type { Figure, Unit } from "./api";
import { t } from "./lang";

export const LOCALE = t("ru-RU", "en-GB");
const round = new Intl.NumberFormat(LOCALE, { maximumFractionDigits: 0 });
const tenths = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 1, maximumFractionDigits: 1 });
const hundredths = new Intl.NumberFormat(LOCALE, { minimumFractionDigits: 2, maximumFractionDigits: 2 });
const significant = new Intl.NumberFormat(LOCALE, { maximumSignificantDigits: 3 });
const fourDigits = new Intl.NumberFormat(LOCALE, { maximumSignificantDigits: 4 });
const minus = (s: string) => s.replace(/^-(?=0([.,]0+)?$)/, "").replace("-", "−");

/** Whole from 100 up, one decimal below. */
export const number = (v: number) => minus((Math.abs(v) >= 100 ? round : tenths).format(v));
/** For factors, which can be very small. */
export const precise = (v: number) => minus(significant.format(v));
/** For the working of a figure: enough digits to multiply it out. */
export const exact = (v: number) => (Math.abs(v) >= 1000 ? whole(v) : minus(fourDigits.format(v)));
export const whole = (v: number) => minus(round.format(v));

/** Four digits at every size, so that a reader can multiply it out. */
export const exactPercent = (share: number) => `${fourDigits.format(100 * share)}%`;

const MILLIONS = t("\u00a0млн\u00a0т", "\u00a0Mt");
const BILLIONS = t("\u00a0млрд\u00a0т", "\u00a0Gt");
const THOUSANDS = t("\u00a0тыс.\u00a0т", "\u00a0kt");
const TONNES = t("\u00a0т", "\u00a0t");
const unitOf = (text: string) => [MILLIONS, THOUSANDS, TONNES].find((unit) => text.endsWith(unit))!;
/** Tonnes in the unit a person would say. */
export function mass(tonnes: number): string {
  const size = Math.abs(tonnes);
  if (size >= 1e9) return `${precise(tonnes / 1e9)}${BILLIONS}`;
  if (size >= 1e6) return `${precise(tonnes / 1e6)}${MILLIONS}`;
  if (size >= 1000) return `${number(tonnes / 1000)}${THOUSANDS}`;
  return `${whole(tonnes)}${TONNES}`;
}
/** For a figure of a few tonnes, which needs its tenths. */
export const fewTonnes = (tonnes: number) => `${number(tonnes)}${TONNES}`;
/** «5,73–7,23 млн т»: the unit once, unless the two ends need different ones. */
export function range({ low, high }: Figure): string {
  if (low === null || high === null) return t("нет", "none");
  const [from, to] = [low, high].map((v) =>
    Math.abs(v) >= 1e6 ? `${minus(hundredths.format(v / 1e6))}${MILLIONS}` : mass(v),
  ) as [string, string];
  return `${unitOf(from) === unitOf(to) ? from.slice(0, -unitOf(to).length) : from}–${to}`;
}
export const percent = (share: number) =>
  share > 0 && share < 0.001 ? t("<0,1%", "<0.1%") : `${(share < 0.1 ? tenths : round).format(100 * share)}%`;
export const people = (v: number) =>
  t(
    v >= 1e6 ? `${precise(v / 1e6)}\u00a0млн жителей` : `${whole(v / 1000)}\u00a0тыс. жителей`,
    v >= 1e6 ? `${precise(v / 1e6)}\u00a0million people` : `${whole(1000 * Math.round(v / 1000))} people`,
  );
export const change = (tonnes: number) =>
  Math.abs(tonnes) < 0.5 ? mass(0) : `${tonnes > 0 ? "+" : ""}${mass(tonnes)}`;

export const isCity = ({ name_en }: Unit) => name_en.endsWith("city");
/** «Зафарабадский район», «Джизак», «Джизакская область»; Zafarobod District, Jizzakh city, Jizzakh Region. */
export const areaName = (unit: Unit) =>
  t(
    (unit.name_ru ?? unit.name_en).replace(/\s+/g, " ").replace("Город ", ""),
    unit.unit_type === "district" && !isCity(unit) ? `${unit.name_en} District` : unit.name_en,
  );
/** For the map and the list of areas, where «район» goes without saying. */
export const shortName = (unit: Unit) => areaName(unit).replace(/ (район|District)$/, "");
