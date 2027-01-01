import { Popover } from "@base-ui/react/popover";
import { ArrowDown, BookOpen, ExternalLink } from "lucide-react";
import { CardHead } from "./Info";
import { t } from "./lang";
import { type Cite as Origin, SOURCES } from "./sources";

/** The small book beside a figure. It opens to the exact places the figure comes from. */
function Cite({ cites }: { cites: Origin[] }) {
  if (!cites.length) return null;
  const bySource = [...Map.groupBy(cites, (c) => c.source)].map(([id, places]) => ({
    places,
    ...SOURCES.find((s) => s.id === id)!,
  }));
  return (
    <Popover.Root>
      <Popover.Trigger
        openOnHover
        delay={150}
        className="cite"
        aria-label={`${t("Источник", "Source")}: ${bySource.map((s) => s.title).join(", ")}`}
      >
        <BookOpen size={14} aria-hidden />
      </Popover.Trigger>
      <Popover.Portal>
        <Popover.Positioner sideOffset={6} collisionPadding={12} className="positioner">
          <Popover.Popup className="popup">
            <Popover.Title className="sr-only">{t("Источник", "Source")}</Popover.Title>
            {bySource.map(({ id, places, title, icon }) => (
              <section key={id}>
                <CardHead icon={icon} title={title} />
                <Places cites={places} />
                <a href={`#source-${id}`}>
                  <ArrowDown size={14} aria-hidden /> {t("К списку источников", "To the list of sources")}
                </a>
              </section>
            ))}
          </Popover.Popup>
        </Popover.Positioner>
      </Popover.Portal>
    </Popover.Root>
  );
}

/** A name with its source. The book stays on the line of the last word. */
export function Named({ name, cites }: { name: string; cites: Origin[] }) {
  const last = name.lastIndexOf(" ") + 1;
  return (
    <>
      {name.slice(0, last)}
      <span className="keep">
        {name.slice(last)}
        <Cite cites={cites} />
      </span>
    </>
  );
}

/** What was taken, and where exactly it stands. */
export function Places({ cites }: { cites: Origin[] }) {
  return (
    <ul className="places">
      {cites.map(({ what, place, url, isDefault }) => (
        <li key={what + place}>
          <span>
            {what}
            {isDefault && <em> {t("временное значение", "temporary value")}</em>}
          </span>
          <a href={url} target="_blank" rel="noreferrer">
            {place}{" "}
            <ExternalLink
              size={14}
              aria-label={
                url.endsWith(".csv")
                  ? t("скачать таблицу", "download the table")
                  : t("откроется в новой вкладке", "opens in a new tab")
              }
            />
          </a>
        </li>
      ))}
    </ul>
  );
}
