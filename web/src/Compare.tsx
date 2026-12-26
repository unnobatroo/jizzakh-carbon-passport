import { type Area, REGION } from "./api";
import { shortName } from "./format";
import type { Metric } from "./parts";

type Props = { areas: Area[]; metric: Metric; year: number; selected: string; onSelect: (code: string) => void };

/** The districts in order of size. Pressing one opens it. */
export function Compare({ areas, metric, year, selected, onSelect }: Props) {
  const rows = ranked(areas, metric, year);
  return (
    <ol className="compare">
      {rows.map(({ unit, value }) => (
        <li key={unit.code}>
          <button type="button" aria-pressed={unit.code === selected} onClick={() => onSelect(unit.code)}>
            <span>{shortName(unit)}</span>
            <span className="bar"><i style={{ width: `${(100 * value) / rows[0]!.value}%`, background: metric.colour }} /></span>
            <b>{metric.label(value)}</b>
          </button>
        </li>
      ))}
    </ol>
  );
}

export const ranked = (areas: Area[], metric: Metric, year: number) =>
  areas.filter((a) => a.unit.code !== REGION).map(({ unit, years }) => ({ unit, value: metric.value(years.find((y) => y.year === year)!) })).sort((a, b) => b.value - a.value);
