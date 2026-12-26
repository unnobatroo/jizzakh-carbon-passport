import { BookOpen } from "lucide-react";
import { useEffect, useState } from "react";
import { type Area, type Districts, get, type GridFactor, type Overview, type Plant, REGION, type Run } from "./api";
import { DistrictMap } from "./DistrictMap";
import { areaName } from "./format";
import { Info } from "./Info";
import { Layers } from "./Layers";
import { METRICS } from "./metrics";
import { Story } from "./Story";
import { Tortoise } from "./Tortoise";

type Inventory = { run: Run; areas: Area[]; districts: Districts; plants: Plant[]; grid: GridFactor[] };

async function loadInventory(): Promise<Inventory> {
  const [overview, districts, plants] = await Promise.all([get<Overview>("/passports"), get<Districts>("/layers/geojson"), get<Plant[]>("/point-sources")]);
  return { run: overview.run, areas: overview.units, districts, plants, grid: overview.grid_factor };
}

export function App() {
  const [inventory, setInventory] = useState<Inventory>();
  const [failed, setFailed] = useState(false);
  const load = () => {
    setFailed(false);
    loadInventory().then(setInventory, () => setFailed(true));
  };
  useEffect(load, []);
  if (failed)
    return <main className="message" role="alert"><Tortoise pose="lost" /><h1>Данные не загрузились</h1><p>Сервер не отвечает. Попробуйте через минуту.</p><button type="button" onClick={load}>Повторить</button></main>;
  if (!inventory) return <Loading />;
  return <Page {...inventory} />;
}

/** The page's own layout, still empty, so nothing jumps when the figures arrive. */
const Loading = () => (
  <>
    <header className="top"><strong>Углеродный паспорт</strong><i className="blank" /><i className="blank" /></header>
    <main className="page loading" aria-busy="true">
      <div className="map" />
      <div className="story">
        <p className="sr-only" role="status">Загружаем данные…</p>
        <section><i /><i /><i /><i /><i /><i /><i /><i /></section>
        <section><i /><i /></section>
      </div>
    </main>
  </>
);

type View = { code: string; year: number };

/** The address holds the view, so a link opens the same place. */
function viewFromAddress(areas: Area[]): View {
  const query = new URLSearchParams(location.search);
  const years = areas[0]!.years.map((y) => y.year);
  return {
    code: areas.find((a) => a.unit.code === query.get("area"))?.unit.code ?? REGION,
    year: years.find((y) => y === Number(query.get("year"))) ?? years.at(-1)!,
  };
}

function Page({ run, areas, districts, plants, grid }: Inventory) {
  const [{ code, year }, setView] = useState(() => viewFromAddress(areas));
  const [layer, setLayer] = useState("total");
  const [pinned, setPinned] = useState("");
  useEffect(() => {
    if (!window.SNAPSHOT) history.replaceState(null, "", `?area=${code}&year=${year}${location.hash}`);
  }, [code, year]);

  const area = areas.find((a) => a.unit.code === code)!;
  const onArea = (next: string) => {
    setPinned("");
    setView((v) => ({ ...v, code: next }));
  };
  /** Shows a plant on the map in the year of its event. Pressing again goes back. */
  const onPin = (plant: string, next: number) => {
    setPinned(pinned === plant && year === next ? "" : plant);
    onYear(next);
    document.querySelector(".map")!.scrollIntoView({ block: "nearest" });
  };
  const onYear = (next: number) => setView((v) => ({ ...v, year: next }));
  const metric = METRICS.find((m) => m.key === layer)!;

  return (
    <>
      <header className="top">
        <strong>Углеродный паспорт</strong>
        {!run.is_published && <Info about="Что значит «черновик»" className="draft" trigger="Черновик"><p>Цифры ещё не утверждены.</p></Info>}
        <select aria-label="Территория" value={code} onChange={(e) => onArea(e.target.value)}>
          {areas.map(({ unit }) => <option key={unit.code} value={unit.code}>{areaName(unit)}</option>)}
        </select>
        <select aria-label="Год" value={year} onChange={(e) => onYear(Number(e.target.value))}>
          {area.years.map((y) => <option key={y.year}>{y.year}</option>)}
        </select>
        <a href="#sources"><BookOpen size={16} aria-hidden /> Источники</a>
      </header>
      <main className="page">
        <div className="map">
          <DistrictMap {...{ districts, areas, plants, metric, year }} selected={code} pinned={pinned} onSelect={(next) => onArea(next === code ? REGION : next)} />
          <Layers chosen={layer} onChoose={setLayer} />
        </div>
        <Story {...{ areas, area, plants, grid, metric, year, pinned, onArea, onYear, onPin }} onLayer={setLayer} />
      </main>
    </>
  );
}
