import { Popover } from "@base-ui/react/popover";
import { ArrowDown, ExternalLink } from "lucide-react";
import { type Cite as Origin, SOURCES, sourceNumber } from "./sources";

/** The small number beside a figure. It opens to the exact place the figure comes from. */
export function Cite({ cites }: { cites: Origin[] }) {
  const bySource = Map.groupBy(cites, (c) => c.source);
  return [...bySource].map(([id, places]) => {
    const { title } = SOURCES.find((s) => s.id === id)!;
    return (
      <Popover.Root key={id}>
        <Popover.Trigger openOnHover delay={150} className="cite" aria-label={`Источник ${sourceNumber(id)}: ${title}`}>{sourceNumber(id)}</Popover.Trigger>
        <Popover.Portal>
          <Popover.Positioner sideOffset={6} collisionPadding={12} className="positioner">
            <Popover.Popup className="popup">
              <Popover.Title render={<strong />}>{title}</Popover.Title>
              <Places cites={places} />
              <a href={`#source-${id}`}><ArrowDown size={15} aria-hidden /> Всё из этого источника</a>
            </Popover.Popup>
          </Popover.Positioner>
        </Popover.Portal>
      </Popover.Root>
    );
  });
}

/** What was taken, and where exactly it stands. */
export function Places({ cites }: { cites: Origin[] }) {
  return (
    <ul className="places">
      {cites.map(({ what, place, url, isDefault }) => (
        <li key={what + place}>
          <span>{what}{isDefault && <em> стандартное значение МГЭИК</em>}</span>
          {url ? <a href={url}>{place} <ExternalLink size={13} aria-label="скачать таблицу" /></a> : <small>{place}</small>}
        </li>
      ))}
    </ul>
  );
}
