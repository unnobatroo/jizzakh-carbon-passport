import { Axis, lines, marksTo, unitFor } from "./Axis";
import type { Area } from "./api";
import { number } from "./format";
import { t } from "./lang";
import { PARTS, partsOf } from "./parts";
import { Swatch } from "./Swatch";

type Props = { area: Area; year: number; open: string; onYear: (year: number) => void };

/** Scope 1 by year. A column shows what the total is made of; the thin line on it, the likely range. Pressing one opens that year. The open year carries its figure, the others are read off the scale. */
export function YearColumns({ area, year, open, onYear }: Props) {
  const marks = marksTo(
    Math.max(...area.years.map((y) => y.gross_scope1_tco2e.high ?? y.gross_scope1_tco2e.value ?? 0)),
  );
  const top = marks.at(-1)!;
  const { by, unit } = unitFor(top);
  const isShown = area.years.some((y) => partsOf(y, "scope_1").some((p) => p.part === open)); // a year without the open part goes quiet too
  const height = (tonnes: number) => `${(100 * tonnes) / top}%`;
  return (
    <>
      <small className="caption">
        {unit} {t("CO₂-экв.", "CO₂e")}{" "}
        <span aria-hidden="true">
          <u /> {t("диапазон", "range")}
        </span>
      </small>
      {/* biome-ignore lint/a11y/useSemanticElements: a fieldset is for fields, and these are buttons of a chart */}
      <div
        className="years"
        role="group"
        aria-label={t(`Выбросы по годам, ${unit} CO₂-экв.`, `Emissions by year, ${unit} CO₂e`)}
        style={lines(marks)}
      >
        <span>
          <Axis marks={marks} by={by} />
          <small aria-hidden="true">&nbsp;</small>
        </span>
        {area.years.map((y) => {
          const { value, low, high } = y.gross_scope1_tco2e;
          const label = number((value ?? 0) / by);
          return (
            <button
              key={y.year}
              type="button"
              aria-pressed={y.year === year}
              aria-label={`${y.year}: ${label}`}
              onClick={() => onYear(y.year)}
            >
              <span className="stack lined">
                {partsOf(y, "scope_1").map((p) => (
                  <i
                    key={p.part}
                    data-quiet={(isShown && p.part !== open) || undefined}
                    style={{ height: height(p.tco2e), background: PARTS[p.part]!.colour }}
                  />
                ))}
                {low !== null && high !== null && <u style={{ bottom: height(low), height: height(high - low) }} />}
                <b style={{ bottom: height(high ?? value ?? 0) }}>{label}</b>
              </span>
              <small>{y.year}</small>
            </button>
          );
        })}
      </div>
      <ul className="legend" aria-hidden="true">
        {partsOf(area.years.at(-1)!, "scope_1").map((p) => (
          <li key={p.part}>
            <Swatch {...PARTS[p.part]!} />
            {PARTS[p.part]!.name}
          </li>
        ))}
      </ul>
    </>
  );
}
