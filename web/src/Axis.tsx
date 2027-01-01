import type { CSSProperties } from "react";
import { precise } from "./format";
import { t } from "./lang";

/** Round marks from zero to just past the largest value, at most five of them. */
export function marksTo(largest: number): number[] {
  if (!(largest > 0)) return [0, 1];
  const size = 10 ** Math.floor(Math.log10(largest / 4));
  const step = [1, 2, 2.5, 5, 10].map((v) => v * size).find((s) => largest / s <= 4)!;
  return Array.from({ length: Math.ceil(largest / step - 1e-9) + 1 }, (_, i) => i * step);
}

const SIZES: [from: number, unit: string][] = [
  [1e6, t("млн т", "Mt")],
  [1e3, t("тыс. т", "kt")],
  [0, t("т", "t")],
];
/** The unit a scale of tonnes is written in. */
export const unitFor = (largest: number) => {
  const [from, unit] = SIZES.find(([size]) => largest >= size)!;
  return { by: from || 1, unit };
};

/** For the chart: how many steps its lines and bars share. `.lined` inside it draws a thin line at every mark. */
export const lines = (marks: number[]) => ({ "--steps": marks.length - 1 }) as CSSProperties;

/** The numbers of a scale, each centred on its line. A caption names the unit once. Figures for screen readers are on the bars. */
export const Axis = ({ marks, by = 1 }: { marks: number[]; by?: number }) => (
  <span className="axis" aria-hidden="true">
    {marks.map((v, i) => (
      <small key={v} style={{ "--at": `${(100 * i) / (marks.length - 1)}%` } as CSSProperties}>
        {precise(v / by)}
      </small>
    ))}
  </span>
);
