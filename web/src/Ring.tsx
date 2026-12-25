import { arc, pie } from "d3-shape";
import type { AreaYear } from "./api";
import { type Layer, PARTS, slices } from "./layers";

const HOLE = 0.52;
const segment = arc<{ startAngle: number; endAngle: number }>();
const divide = pie<number>().sort(null);

type Props = { year: AreaYear; layer: Layer; radius: (value: number) => number };

/** One area as a ring: its surface is the amount, its slices what it is made of, its pale rim the high end of the range. */
export function Ring({ year, layer, radius }: Props) {
  const { value, high, low } = layer.figure(year);
  const size = radius(value ?? 0);
  const rim = Math.max(size + 2, radius(Math.max(Math.abs(high ?? 0), Math.abs(low ?? 0))));
  // Net balance and Scope 1 / person are results, not sums of parts, so they stay one colour.
  const parts = layer.id === "net" || layer.id === "person" ? [] : slices(year, layer);
  const box = 2 * rim + 2;
  return (
    <svg width={box} height={box} viewBox={`${-box / 2} ${-box / 2} ${box} ${box}`} aria-hidden="true">
      <circle r={rim} className="rim" />
      <circle r={size + 1.5} className="plate" />
      {parts.length === 0 && <path d={segment({ innerRadius: size * HOLE, outerRadius: size, startAngle: 0, endAngle: 2 * Math.PI } as never)!} className="whole" />}
      {divide(parts.map((p) => Math.abs(p.tco2e))).map((slice, i) => (
        <path key={parts[i]!.part} d={segment({ ...slice, innerRadius: size * HOLE, outerRadius: size } as never)!} fill={PARTS[parts[i]!.part]!.colour} className="slice" />
      ))}
    </svg>
  );
}
