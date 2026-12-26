import { BookOpen, FolderGit2 } from "lucide-react";
import { useEffect, useState } from "react";
import { type Area, type Districts, get, type GridFactor, type Overview, type Plant, REGION, type Run } from "./api";
import { DistrictMap } from "./DistrictMap";
import { areaName } from "./format";
import { Draft } from "./Info";
import { Layers } from "./Layers";
import { type Ground, GROUNDS } from "./grounds";
import { METRICS } from "./metrics";
import { Story } from "./Story";
import { REPO } from "./sources";
import { Tortoise } from "./Tortoise";
import { OTHER, langQuery, remember, t } from "./lang";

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
    return <main className="message" role="alert"><Tortoise pose="lost" /><h1>{t("Данные не загрузились", "The data did not load")}</h1><p>{t("Сервер не отвечает. Попробуйте через минуту.", "The server is not answering. Try again in a minute.")}</p><button type="button" onClick={load}>{t("Повторить", "Try again")}</button></main>;
  if (!inventory) return <Loading />;
  return <Page {...inventory} />;
}

/** The page's own layout, still empty, so nothing jumps when the figures arrive. */
const Loading = () => (
  <>
    <header className="top"><strong>{t("Углеродный паспорт", "Carbon passport")}</strong><i className="blank" /><i className="blank" /></header>
    <main className="page loading" aria-busy="true">
      <div className="map" />
      <div className="story">
        <p className="sr-only" role="status">{t("Загружаем данные…", "Loading data…")}</p>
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
  const [ground, setGround] = useState<Ground>();
  const [pinned, setPinned] = useState("");
  useEffect(() => {
    if (!window.SNAPSHOT) history.replaceState(null, "", `?area=${code}&year=${year}${langQuery}${location.hash}`);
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
  const onLayer: typeof setLayer = (next) => {
    setGround(undefined);
    setLayer(next);
  };

  return (
    <>
      <header className="top">
        <strong>{t("Углеродный паспорт", "Carbon passport")}</strong>
        {!run.is_published && <Draft />}
        <select aria-label={t("Территория", "Area")} value={code} onChange={(e) => onArea(e.target.value)}>
          {areas.map(({ unit }) => <option key={unit.code} value={unit.code}>{areaName(unit)}</option>)}
        </select>
        <select aria-label={t("Год", "Year")} value={year} onChange={(e) => onYear(Number(e.target.value))}>
          {area.years.map((y) => <option key={y.year}>{y.year}</option>)}
        </select>
        <a href="#sources"><BookOpen size={16} aria-hidden /> <span>{t("Источники", "Sources")}</span></a>
        <a className="repo" href={REPO}><FolderGit2 size={16} aria-hidden /> <span>GitHub</span></a>
        {!window.SNAPSHOT && <a className="lang" href={`?area=${code}&year=${year}&lang=${OTHER}`} hrefLang={OTHER} lang={OTHER} aria-label={t("English version", "Русская версия")} onClick={() => remember(OTHER)}>{t("EN", "РУ")}</a>}
      </header>
      <main className="page">
        <div className="map">
          <DistrictMap {...{ districts, areas, plants, metric, ground, year }} selected={code} pinned={pinned} onSelect={(next) => onArea(next === code ? REGION : next)} />
          <Layers chosen={ground?.key ?? layer} onChoose={(key) => (METRICS.some((m) => m.key === key) ? onLayer(key) : setGround(GROUNDS.find((g) => g.key === key)))} />
        </div>
        <Story {...{ areas, area, plants, grid, metric, year, pinned, onArea, onYear, onPin }} isDraft={!run.is_published} onLayer={onLayer} />
      </main>
    </>
  );
}
