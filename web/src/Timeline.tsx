import { Database, Factory, Flame, History, type LucideIcon, MapPin, PowerOff } from "lucide-react";
import type { Area, Plant } from "./api";
import { Named } from "./Cite";
import { Heading } from "./Heading";
import { type Event, eventsOf } from "./events";

const ICONS: Record<Event["kind"], LucideIcon> = { opened: Factory, fuel: Flame, stopped: PowerOff, data: Database };

type Props = { area: Area; plants: Plant[]; pinned: string; onPin: (plant: string, year: number) => void };

/** One trail in order of time. A filled point happened on the ground, a hollow one changed only in the data. */
export function Timeline({ area, plants, pinned, onPin }: Props) {
  return (
    <section id="timeline">
      <Heading icon={History} title="Хронология" />
      <ul className="legend"><li><span className="point" /> событие</li><li><span className="point" data-kind="data" /> изменение в данных</li></ul>
      <ol className="trail">
        {eventsOf(area.notes, plants).map(({ kind, when, title, text, cites, plant, year }) => {
          const Icon = ICONS[kind];
          return (
            <li key={when + title} data-kind={kind}>
              <span className="point"><Icon size={14} aria-hidden /></span>
              <time>{when}</time>
              <div>
                <h3><Named name={title} cites={cites} /></h3>
                <p>{kind === "data" && <span className="sr-only">Изменение в данных. </span>}{text}</p>
              </div>
              {plant && kind !== "data" && <button type="button" aria-pressed={pinned === plant} aria-label={`Показать на карте: ${title}`} onClick={() => onPin(plant, year)}><MapPin size={16} aria-hidden /> <span>На карте</span></button>}
            </li>
          );
        })}
      </ol>
    </section>
  );
}
