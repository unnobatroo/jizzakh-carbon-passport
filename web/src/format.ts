import type { Figure } from "./api";

const fixed = (digits: number) => new Intl.NumberFormat("en-GB", { minimumFractionDigits: digits, maximumFractionDigits: digits });
const [whole, tenths] = [fixed(0), fixed(1)];
const significant = new Intl.NumberFormat("en-GB", { maximumSignificantDigits: 4 });
const minus = (s: string) => s.replace("-", "−"); // a true minus sign keeps columns aligned

/** Whole numbers from 100 up, one decimal below. */
export const number = (v: number | null) =>
  v === null ? "no data" : minus((Math.abs(v) >= 100 ? whole : tenths).format(v)).replace(/^−0\.0$/, "0.0");
/** For factors, which can be very small. */
export const precise = (v: number) => minus(significant.format(v));
export const range = ({ low, high }: Figure) => (low === null || high === null ? "" : `${number(low)} to ${number(high)}`);
export const sentence = (s: string) => s.charAt(0).toUpperCase() + s.slice(1);
