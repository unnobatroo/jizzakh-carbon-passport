import { Info, X } from "lucide-react";
import { useEffect, useMemo, useRef, useState } from "react";
import { type Area, classLimits, colourOf, type Districts, get, isDiverging, type Layer, type LayerId, LAYERS, number, type Overview, type Plant, REGION, type Run } from "./data";
import { MAKI_INDUSTRY, MapView } from "./MapView";
import { PassportPanel } from "./PassportPanel";

type Loaded = { overview: Overview; districts: Districts; plants: Plant[] };

export function App() {
  const [loaded, setLoaded] = useState<Loaded>();
  const [error, setError] = useState<string>();
  const load = () => {
    setError(undefined);
    Promise.all([get<Overview>("/passports"), get<Districts>("/layers/geojson"), get<Plant[]>("/point-sources")]).then(
      ([overview, districts, plants]) => setLoaded({ overview, districts, plants }),
      (e: Error) => setError(e.message),
    );
  };
  useEffect(load, []);
  if (error)
    return <main className="message" role="alert"><h1>The inventory did not load</h1><p>{error}. Check that the API is running and holds at least one run.</p><button type="button" onClick={load}>Try again</button></main>;
  if (!loaded) return <main className="message" aria-busy="true"><p>Loading the inventory…</p></main>;
  return <Tool {...loaded} />;
}

function Tool({ overview, districts, plants }: Loaded) {
  const { run, units } = overview;
  const years = units[0]!.years.map((y) => y.year);
  const [first, last] = [years[0]!, years.at(-1)!];
  // The address holds the view, so a link opens the same place.
  const [view, setView] = useState(() => {
    const q = new URLSearchParams(location.search);
    const year = Number(q.get("year"));
    return {
      code: units.some((u) => u.unit.code === q.get("area")) ? q.get("area")! : REGION,
      layer: LAYERS.find((l) => l.id === q.get("layer"))?.id ?? ("scope1" as LayerId),
      year: years.includes(year) ? year : last,
    };
  });
  useEffect(() => {
    if (!window.SNAPSHOT) history.replaceState(null, "", `?area=${view.code}&layer=${view.layer}&year=${view.year}`);
  }, [view]);
  const [showPlants, setShowPlants] = useState(true);
  const about = useRef<HTMLDialogElement>(null);

  const layer = LAYERS.find((l) => l.id === view.layer)!;
  const limits = useMemo(() => classLimits(layer, units), [layer, units]);
  const names = useMemo(() => new Map(units.map((u) => [u.unit.code, u.unit.name_en])), [units]);
  const onSelect = (code: string) => {
    setView((v) => ({ ...v, code }));
    // On a phone the passport is below the map and the list.
    if (matchMedia("(max-width: 900px)").matches) document.querySelector(".passport")!.scrollIntoView({ behavior: "smooth" });
  };

  return (
    <div className="tool">
      <header className="bar">
        <h1>Jizzakh carbon passport</h1>
        {!run.is_published && <p className="draft">Draft, not published</p>}
        <div className="year">
          <label htmlFor="year">Year</label>
          <input id="year" type="range" min={first} max={last} value={view.year} list="years" onChange={(e) => setView({ ...view, year: Number(e.target.value) })} />
          <datalist id="years">{years.map((y) => <option key={y} value={y} />)}</datalist>
          <output htmlFor="year">{view.year}</output>
        </div>
        <button type="button" className="quiet" onClick={() => about.current!.showModal()}><Info size={16} aria-hidden /> About the figures</button>
      </header>

      <main>
        <aside className="side" aria-label="Map layers and districts">
          <fieldset>
            <legend>Show on the map</legend>
            {LAYERS.map((l) => (
              <label key={l.id} className="layer">
                <input type="radio" name="layer" checked={l.id === layer.id} onChange={() => setView({ ...view, layer: l.id })} />
                <span>{l.name}<small>{l.hint}</small></span>
              </label>
            ))}
            <label className="layer plants">
              <input type="checkbox" checked={showPlants} onChange={(e) => setShowPlants(e.target.checked)} />
              <span>Cement plants</span>
              <i className="plant" dangerouslySetInnerHTML={{ __html: MAKI_INDUSTRY }} />
            </label>
          </fieldset>
          <Ranking areas={units} layer={layer} limits={limits} year={view.year} selected={view.code} onSelect={onSelect} />
        </aside>
        <div className="stage">
          <MapView {...{ districts, plants, layer, limits, showPlants, names, onSelect }} areas={units} year={view.year} selected={view.code} />
          <Legend layer={layer} limits={limits} areas={units} />
        </div>
        <PassportPanel area={units.find((u) => u.unit.code === view.code)!} {...{ layer, plants, names, onSelect }} year={view.year} />
      </main>
      <About ref={about} run={run} />
    </div>
  );
}

function Legend({ layer, limits, areas }: { layer: Layer; limits: number[]; areas: Area[] }) {
  const values = areas.filter((a) => a.unit.code !== REGION).flatMap((a) => a.years.map((y) => layer.figure(y).value ?? 0));
  return (
    <div className="legend">
      <p>{layer.name}, {layer.unit}{layer.id !== "person" && " a year"}</p>
      <ol style={{ gridTemplateColumns: `repeat(${layer.colours.length}, 1fr)` }}>
        {layer.colours.map((c, i) => <li key={c}><i style={{ background: c }} />{i < limits.length && <span>{number(limits[i]!).replace(/\.0$/, "")}</span>}</li>)}
      </ol>
      {isDiverging(layer) && <p className="ends"><span>Takes up</span><span>Emits</span></p>}
      <p className="muted">All years: {number(Math.min(...values))} to {number(Math.max(...values))}</p>
    </div>
  );
}

type RankingProps = { areas: Area[]; layer: Layer; limits: number[]; year: number; selected: string; onSelect: (code: string) => void };
function Ranking({ areas, layer, limits, year, selected, onSelect }: RankingProps) {
  const rows = areas
    .filter((a) => a.unit.code !== REGION)
    .map((a) => ({ code: a.unit.code, name: a.unit.name_en, value: layer.figure(a.years.find((y) => y.year === year)!).value ?? 0 }))
    .sort((a, b) => Math.abs(b.value) - Math.abs(a.value));
  const largest = Math.abs(rows[0]!.value) || 1;
  return (
    <section className="ranking" aria-labelledby="ranking">
      <h2 id="ranking">Districts, {year} <span className="muted">{layer.unit}</span></h2>
      <ol>
        {rows.map((r) => (
          <li key={r.code}>
            <button type="button" aria-pressed={r.code === selected} onClick={() => onSelect(r.code === selected ? REGION : r.code)}>
              <span>{r.name}</span><b>{number(r.value)}</b>
              <i style={{ width: `${(100 * Math.abs(r.value)) / largest}%`, background: colourOf(r.value, limits, layer.colours) }} />
            </button>
          </li>
        ))}
      </ol>
    </section>
  );
}

function About({ ref, run }: { ref: React.RefObject<HTMLDialogElement | null>; run: Run }) {
  return (
    <dialog ref={ref} aria-labelledby="about" onClick={(e) => e.target === ref.current && ref.current!.close()}>
      <div>
        <button type="button" className="quiet close" onClick={() => ref.current!.close()} aria-label="Close"><X size={18} aria-hidden /></button>
        <h2 id="about">About the figures</h2>
        <p>Most district figures are shares of a regional total, split by population, herds or sown area. Only the cement plants are booked where they stand. Use the ranges, not just the middle value.</p>
        <p>Scope 2 is the electricity a district uses, wherever it was generated. It is never added to Scope 1 or to the net balance. Greenness is not counted as uptake: annual crops release what they take up.</p>
        <h3>Notes of this run</h3>
        {run.methodology_notes.split("\n\n").map((note) => {
          const [, title, text] = note.match(/^([^:]{1,40}): ([^]*)$/) ?? ["", "", note];
          return <p key={note}>{title && <strong>{title}. </strong>}{text![0]!.toUpperCase() + text!.slice(1)}</p>;
        })}
        <p className="muted small">Run {run.version_tag}, {new Date(run.created_at).toLocaleDateString("en-GB", { dateStyle: "long" })}, warming potentials {run.gwp_ar_version}. Boundaries: OCHA, CC BY-IGO. Background map: OpenFreeMap, OpenMapTiles, OpenStreetMap contributors (ODbL).</p>
      </div>
    </dialog>
  );
}
