import type { Area } from "./api";
import { number } from "./format";
import { partsOf, PARTS } from "./parts";
import { t } from "./lang";

type Props = { area: Area; year: number; open: string; onYear: (year: number) => void };

/** Scope 1 by year. A column shows what the total is made of; the thin line on it, the likely range. Pressing one opens that year. */
export function YearColumns({ area, year, open, onYear }: Props) {
  const top = Math.max(...area.years.map((y) => y.gross_scope1_tco2e.high ?? 0));
  const isShown = area.years.some((y) => partsOf(y, "scope_1").some((p) => p.part === open)); // a year without the open part goes quiet too
  const isLarge = area.years.some((y) => (y.gross_scope1_tco2e.value ?? 0) >= 1e6);
  const height = (tonnes: number) => `${(100 * tonnes) / top}%`;
  return (
    <>
      <div className="years" role="group" aria-label={t(`Выбросы по годам, ${isLarge ? "млн" : "тыс."} т CO₂-экв.`, `Emissions by year, ${isLarge ? "Mt" : "kt"} CO₂e`)}>
        {area.years.map((y) => {
          const { value, low, high } = y.gross_scope1_tco2e;
          const label = number((value ?? 0) / (isLarge ? 1e6 : 1e3));
          return (
            <button key={y.year} type="button" aria-pressed={y.year === year} aria-label={`${y.year}: ${label}`} onClick={() => onYear(y.year)}>
              <span className="stack">
                {partsOf(y, "scope_1").map((p) => <i key={p.part} data-quiet={(isShown && p.part !== open) || undefined} style={{ height: height(p.tco2e), background: PARTS[p.part]!.colour }} />)}
                {low !== null && high !== null && <u style={{ bottom: height(low), height: height(high - low) }} />}
                <b style={{ bottom: height(high ?? value ?? 0) }}>{label}</b>
              </span>
              <small>{y.year}</small>
            </button>
          );
        })}
      </div>
      <ul className="legend" aria-hidden="true">
        {partsOf(area.years.at(-1)!, "scope_1").map((p) => <li key={p.part}><i style={{ background: PARTS[p.part]!.colour }} />{PARTS[p.part]!.name}</li>)}
        <li><u />{t("диапазон", "range")}</li>
      </ul>
    </>
  );
}
