import { ChevronDown, ExternalLink } from "lucide-react";
import type { Passport } from "./api";
import { Places } from "./Cite";
import { percent } from "./format";
import { PARTS } from "./parts";
import { usesOf } from "./sources";
import { METHOD } from "./words";

const day = (iso: string) => new Date(iso).toLocaleDateString("ru-RU", { day: "numeric", month: "long", year: "numeric" });

/** The numbered list that every small number on the page points to. */
export function Sources({ passport }: { passport: Passport }) {
  return (
    <>
      <ol className="sources">
        {usesOf(passport.components).map(({ id, number, title, by, about, icon: Icon, url, cites, share, parts, copied }) => (
          <li key={id} id={`source-${id}`} tabIndex={-1}>
            <span className="cite">{number}</span>
            <div>
              <a href={url} target="_blank" rel="noreferrer">{title} <ExternalLink size={15} aria-label="откроется в новой вкладке" /></a>
              <p><Icon size={16} aria-hidden /> {about}</p>
              <small>{by}{copied && `. Копия от ${day(copied)}`}</small>
              {cites.length > 0 && (
                <details>
                  <summary>Что взяли: {cites.length} <ChevronDown size={16} aria-hidden className="chevron" /></summary>
                  {parts.length > 0 && <ul className="chips" aria-label="Где использован">{parts.map((p) => <li key={p}><i style={{ background: PARTS[p]!.colour }} />{PARTS[p]!.name}</li>)}</ul>}
                  <Places cites={cites} />
                </details>
              )}
            </div>
            {share > 0.0005 && <span className="amount"><b>{percent(share)}</b><small>выбросов</small></span>}
          </li>
        ))}
      </ol>
      <details className="method">
        <summary>Как мы считали <ChevronDown size={18} aria-hidden className="chevron" /></summary>
        <dl>{METHOD.map(([title, text]) => <div key={title}><dt>{title}</dt><dd>{text}</dd></div>)}</dl>
      </details>
      <p className="fine">Расчёт {passport.run.version_tag} от {day(passport.run.created_at)} Содержит изменённые данные Copernicus Sentinel за 2025 год.</p>
    </>
  );
}
