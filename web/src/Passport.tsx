import { ArrowLeft } from "lucide-react";
import { type Area, REGION } from "./api";
import { Breakdown } from "./Breakdown";
import { number, range } from "./format";
import { Info } from "./Info";
import { type Layer, type LayerId, LAYERS } from "./layers";

type Props = { areas: Area[]; area: Area; layer: Layer; year: number; onArea: (code: string) => void; onLayer: (id: LayerId) => void };

/** The card of one area: its five figures, which also choose what the map shows, and what the chosen one is made of. */
export function Passport({ areas, area, layer, year, onArea, onLayer }: Props) {
  const now = area.years.find((y) => y.year === year)!;
  const [region, ...districts] = areas;
  return (
    <section className="card passport" aria-label={`Carbon passport of ${area.unit.name_en}`}>
      <header>
        {area.unit.code !== REGION && <button type="button" className="round" aria-label="Back to the whole region" title="Whole region" onClick={() => onArea(REGION)}><ArrowLeft size={18} aria-hidden /></button>}
        <select aria-label="Area" value={area.unit.code} onChange={(e) => onArea(e.target.value)}>
          <option value={REGION}>{region!.unit.name_en}</option>
          <optgroup label="Districts">{districts.map(({ unit }) => <option key={unit.code} value={unit.code}>{unit.name_en}</option>)}</optgroup>
        </select>
        <span className="year">{year}</span>
      </header>

      <fieldset className="figures">
        <legend className="sr-only">Figure shown on the map</legend>
        {LAYERS.map((l) => {
          const figure = l.figure(now);
          return (
            <div key={l.id} className="figure">
              <label>
                <input type="radio" name="figure" className="sr-only" checked={l.id === layer.id} onChange={() => onLayer(l.id)} />
                <span>{l.name}</span>
                <b>{number(figure.value)}</b>
                <small>{l.unit}</small>
                <small className="range">{range(figure)}</small>
              </label>
              <Info about={l.name}><p>{l.about}</p><p>The smaller numbers are the likely range (95%).</p></Info>
            </div>
          );
        })}
      </fieldset>

      <Breakdown area={area} now={now} layer={layer} />
    </section>
  );
}
