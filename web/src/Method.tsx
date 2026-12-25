import { BookOpen, ChevronDown, ExternalLink, X } from "lucide-react";
import { useRef } from "react";
import { type Component, REGION, type Run } from "./api";
import { sentence } from "./format";
import { PARTS, partOf } from "./layers";
import { publisher, type Publisher } from "./sources";
import { Tortoise } from "./Tortoise";
import { usePassport } from "./usePassport";

type Use = Publisher & { link: string; licence: string | null; copied: string; tonnes: number; parts: Set<string> };

/** Everything the region's figures rest on, by who published it. A component with two files counts for each in equal shares. */
function usesOf(components: Component[]): Use[] {
  const uses = new Map<string, Use>();
  for (const c of components)
    for (const file of c.files) {
      const who = publisher(file);
      const use = uses.get(who.short) ?? { ...who, link: who.short === "SIAT" ? "https://siat.stat.uz/" : who.link, licence: file.licence, copied: file.retrieved_at, tonnes: 0, parts: new Set<string>() };
      use.tonnes += Math.abs(c.tco2e) / c.files.length;
      use.parts.add(PARTS[partOf(c)]?.name ?? "");
      uses.set(who.short, use);
    }
  return [...uses.values()].sort((a, b) => b.tonnes - a.tonnes);
}

export function Method({ run, year }: { run: Run; year: number }) {
  const dialog = useRef<HTMLDialogElement>(null);
  const { passport } = usePassport(REGION, year);
  const uses = usesOf(passport?.components ?? []);
  const all = uses.reduce((sum, u) => sum + u.tonnes, 0);
  const date = (iso: string) => new Date(iso).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
  return (
    <>
      <button type="button" className="open" onClick={() => dialog.current!.showModal()}><BookOpen size={16} aria-hidden /> Sources and method</button>
      <dialog ref={dialog} aria-labelledby="method" onClick={(e) => e.target === dialog.current && dialog.current!.close()}>
        <div>
          <header><h2 id="method">Sources and method</h2><button type="button" className="round" aria-label="Close" onClick={() => dialog.current!.close()}><X size={18} aria-hidden /></button></header>
          <div className="lead"><Tortoise pose="read" /><p>What the region's {year} figures rest on, by share of their size.</p></div>
          <ul className="publishers">
            {uses.map(({ short, name, icon: Icon, link, tonnes, parts }) => (
              <li key={short}>
                <Icon size={20} aria-hidden />
                <div>
                  <a href={link} target="_blank" rel="noreferrer">{name} <ExternalLink size={13} aria-label="opens in a new tab" /></a>
                  <small>{[...parts].filter(Boolean).join(", ")}</small>
                </div>
                <b>{tonnes / all < 0.01 ? "under 1" : Math.round((100 * tonnes) / all)}%</b>
                <meter value={tonnes} max={all} aria-hidden="true" />
              </li>
            ))}
          </ul>
          <h3>How it is worked out</h3>
          <div className="notes">
            {run.methodology_notes.split("\n\n").map((note) => {
              const [, title, text] = note.match(/^([^:]{1,40}): ([^]*)$/) ?? ["", "Note", note];
              return <details key={note} name="method"><summary><span>{title}</span><ChevronDown size={16} aria-hidden className="chevron" /></summary><p>{sentence(text!)}</p></details>;
            })}
            <details name="method">
              <summary><span>Copies and licences</span><ChevronDown size={16} aria-hidden className="chevron" /></summary>
              {uses.map(({ short, licence, copied }) => <p key={short}><b>{short}</b>, copied {date(copied)}. {licence}.</p>)}
            </details>
          </div>
          <p className="fine">Run {run.version_tag}, {date(run.created_at)}, warming potentials {run.gwp_ar_version}. Boundaries: OCHA, CC BY-IGO. Picture: contains modified Copernicus Sentinel data 2025.</p>
        </div>
      </dialog>
    </>
  );
}
