import { type Area, type AreaYear, REGION, type Slice } from "./api";
import { shortName } from "./format";
import { type Metric, partsOf } from "./parts";
import { Axis, lines, marksTo, unitFor } from "./Axis";
import { t } from "./lang";
import { Mix } from "./PartList";

type Props = { areas: Area[]; metric: Metric; year: number; selected: string; onSelect: (code: string) => void };

/** The districts in order of size, by the figure on the map. Pressing one opens it. */
export function Compare({ areas, metric, year, selected, onSelect }: Props) {
  const rows = ranked(areas, metric, year);
  const isMixed = metric.key === "total" || metric.key === "person";
  const only: Slice[] = [{ scope: "scope_1", part: "", tco2e: 1, low: null, high: null }];
  const marks = marksTo(Math.max(1, rows[0]!.value));
  const top = marks.at(-1)!;
  const { by, unit: unitShown } = unitFor(top);
  return (
    <ol className="compare" style={lines(marks)}>
      {rows.map(({ unit, value, now }) => (
        <li key={unit.code}>
          <button type="button" aria-pressed={unit.code === selected} onClick={() => onSelect(unit.code)}>
            <span>{shortName(unit)}</span>
            <span className="track lined">
              <span style={{ width: `${Math.max(0, (100 * value) / top)}%` }}>
                {isMixed ? <Mix parts={partsOf(now, "scope_1")} /> : <Mix parts={only} colour={metric.colour} />}
              </span>
            </span>
            <b>{metric.label(value)}</b>
          </button>
        </li>
      ))}
      <li aria-hidden="true">
        <small>
          {unitShown} {t("CO₂-экв.", "CO₂e")}
        </small>
        <span className="track">
          <Axis marks={marks} by={by} />
        </span>
      </li>
    </ol>
  );
}

export const ranked = (
  areas: Area[],
  metric: Metric,
  year: number,
): { unit: Area["unit"]; now: AreaYear; value: number }[] =>
  areas
    .filter((a) => a.unit.code !== REGION)
    .map(({ unit, years }) => {
      const now = years.find((y) => y.year === year)!;
      return { unit, now, value: metric.value(now) };
    })
    .sort((a, b) => b.value - a.value);
