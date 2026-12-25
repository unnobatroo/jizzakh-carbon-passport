import { CalendarCheck, Database } from "lucide-react";
import type { Area, Plant } from "./api";
import { number } from "./format";
import { partsOf, PARTS } from "./parts";
import { eventOf } from "./words";

type Props = { area: Area; plants: Plant[]; year: number; onYear: (year: number) => void };

/** Scope 1 by year. A column shows what the total is made of; the thin line on it, the likely range. Pressing one opens that year. */
export function YearColumns({ area, plants, year, onYear }: Props) {
  const top = Math.max(...area.years.map((y) => y.gross_scope1_tco2e.high ?? 0));
  const isLarge = top >= 1e6;
  const height = (tonnes: number) => `${(100 * tonnes) / top}%`;
  const events = area.notes.filter((n) => n.scopes.includes("scope_1")).map((n) => eventOf(n, plants)).sort((a, b) => a.year - b.year);
  return (
    <>
      <div className="years" role="group" aria-label={`Выбросы по годам, ${isLarge ? "млн" : "тыс."} т CO₂-экв.`}>
        {area.years.map((y) => {
          const { value, low, high } = y.gross_scope1_tco2e;
          const label = number((value ?? 0) / (isLarge ? 1e6 : 1e3));
          return (
            <button key={y.year} type="button" aria-pressed={y.year === year} aria-label={`${y.year}: ${label}`} onClick={() => onYear(y.year)}>
              <span className="stack">
                {partsOf(y, "scope_1").map((p) => <i key={p.part} style={{ height: height(p.tco2e), background: PARTS[p.part]!.colour }} />)}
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
        <li><u />вероятный диапазон</li>
      </ul>
      {[true, false].map((isReal) => {
        const [Icon, title] = isReal ? [CalendarCheck, "Что произошло"] : [Database, "Что изменилось только в данных"];
        const listed = events.filter((e) => e.isReal === isReal);
        return listed.length > 0 && (
          <div key={title} className="events">
            <h3><Icon size={18} aria-hidden /> {title}</h3>
            <ul>{listed.map((e) => <li key={e.when + e.text}><b>{e.when}</b><span>{e.text}</span></li>)}</ul>
          </div>
        );
      })}
    </>
  );
}
