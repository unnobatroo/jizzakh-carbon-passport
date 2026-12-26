import { ChevronDown, ExternalLink } from "lucide-react";
import type { Passport } from "./api";
import { Places } from "./Cite";
import { PARTS } from "./parts";
import { usesOf } from "./sources";
import { METHOD } from "./words";

const day = (iso: string) => new Date(iso).toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" }).replace(" г.", "").replaceAll(" ", "\u00a0");

/** The list that every small book on the page points to. */
export function Sources({ passport }: { passport: Passport }) {
  return (
    <>
      <ul className="sources">
        {usesOf(passport.components).map(({ id, title, by, about, icon: Icon, url, cites, parts, copied }) => (
          <li key={id} id={`source-${id}`} tabIndex={-1}>
            <Icon size={16} aria-hidden />
            <div>
              <a href={url} target="_blank" rel="noreferrer">{title} <ExternalLink size={14} aria-label="откроется в новой вкладке" /></a>
              <p>{about}</p>
              <small>{by}{copied && `. Копия от ${day(copied)}`}</small>
              {cites.length > 0 && (
                <details>
                  <summary>Что взято <ChevronDown size={16} aria-hidden className="chevron" /></summary>
                  {parts.length > 0 && <ul className="chips" aria-label="Где использован">{parts.map((p) => <li key={p}><i style={{ background: PARTS[p]!.colour }} />{PARTS[p]!.name}</li>)}</ul>}
                  <Places cites={cites} />
                </details>
              )}
            </div>
          </li>
        ))}
      </ul>
      <details className="more">
        <summary>Как мы считали <ChevronDown size={16} aria-hidden className="chevron" /></summary>
        <dl className="table">{METHOD.map(([title, text]) => <div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}</dl>
      </details>
      <p className="fine">Расчёт {passport.run.version_tag}, {day(passport.run.created_at)}. Содержит изменённые данные Copernicus Sentinel за 2019–2026 годы.</p>
    </>
  );
}
