import { useEffect, useState } from "react";
import { type Area, type Districts, get, type Overview, type Plant, REGION, type Run } from "./api";
import { DistrictMap } from "./DistrictMap";
import { Info } from "./Info";
import { type LayerId, LAYERS } from "./layers";
import { Method } from "./Method";
import { Passport } from "./Passport";
import { Timeline } from "./Timeline";
import { Tortoise } from "./Tortoise";

type Inventory = { run: Run; areas: Area[]; districts: Districts; plants: Plant[] };

async function loadInventory(): Promise<Inventory> {
  const [overview, districts, plants] = await Promise.all([get<Overview>("/passports"), get<Districts>("/layers/geojson"), get<Plant[]>("/point-sources")]);
  return { run: overview.run, areas: overview.units, districts, plants };
}

export function App() {
  const [inventory, setInventory] = useState<Inventory>();
  const [error, setError] = useState<string>();
  const load = () => {
    setError(undefined);
    loadInventory().then(setInventory, (e: Error) => setError(e.message));
  };
  useEffect(load, []);
  if (error)
    return <main className="message card" role="alert"><Tortoise pose="lost" /><h1>The inventory did not load</h1><p>{error}. Check that the API is running and holds at least one run.</p><button type="button" onClick={load}>Try again</button></main>;
  if (!inventory) return <main className="message card" aria-busy="true"><p>Loading the inventory…</p></main>;
  return <Atlas {...inventory} />;
}

type View = { code: string; layer: LayerId; year: number };

/** The address holds the view, so a link opens the same place. */
function viewFromAddress(areas: Area[]): View {
  const query = new URLSearchParams(location.search);
  const years = areas[0]!.years.map((y) => y.year);
  return {
    code: areas.find((a) => a.unit.code === query.get("area"))?.unit.code ?? REGION,
    layer: LAYERS.find((l) => l.id === query.get("layer"))?.id ?? "scope1",
    year: years.find((y) => y === Number(query.get("year"))) ?? years.at(-1)!,
  };
}

function Atlas({ run, areas, districts, plants }: Inventory) {
  const [view, setView] = useState(() => viewFromAddress(areas));
  const change = (next: Partial<View>) => setView((v) => ({ ...v, ...next }));
  useEffect(() => {
    if (!window.SNAPSHOT) history.replaceState(null, "", `?area=${view.code}&layer=${view.layer}&year=${view.year}`);
  }, [view]);
  const layer = LAYERS.find((l) => l.id === view.layer)!;
  const area = areas.find((a) => a.unit.code === view.code)!;

  return (
    <main className="atlas">
      <header className="card title">
        <h1>Jizzakh carbon passport</h1>
        <div>
          {!run.is_published && <span className="draft">Draft</span>}
          <Info about="the rings">
            <strong>How to read a ring</strong>
            <p>Bigger ring, bigger figure. Its colours show what it is made of. The pale rim reaches to the high end of the likely range.</p>
            {!run.is_published && <p>Draft: nobody has approved these figures for publication yet.</p>}
          </Info>
          <Method run={run} year={view.year} />
        </div>
      </header>
      <div className="map">
        <DistrictMap {...{ districts, areas, plants, layer }} year={view.year} selected={view.code} onSelect={(code) => change({ code: code === view.code ? REGION : code })} />
      </div>
      <Passport {...{ areas, area, layer }} year={view.year} onArea={(code) => change({ code })} onLayer={(id) => change({ layer: id })} />
      <Timeline {...{ area, layer, plants }} year={view.year} onYear={(year) => change({ year })} />
    </main>
  );
}
