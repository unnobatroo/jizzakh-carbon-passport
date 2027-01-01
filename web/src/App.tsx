import { ArrowLeft, FolderGit2, Globe, Menu } from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { type Area, type Districts, get, type GridFactor, type Overview, type Plant, REGION, type Run } from "./api";
import { DistrictMap } from "./DistrictMap";
import { FAMILIES, SOURCES_FAMILY, useAddressedFamily, useCurrentFamily } from "./Family";
import { areaName, isCity, LOCALE, shortName } from "./format";
import { Draft } from "./Info";
import { Layers } from "./Layers";
import type { Ground } from "./grounds";
import { METRICS } from "./metrics";
import { NUMBER_FAMILIES, Recalculate } from "./Recalculate";
import { Story } from "./Story";
import { REPO } from "./sources";
import { Tortoise } from "./Tortoise";
import { usePassport } from "./usePassport";
import { OTHER, langQuery, remember, t } from "./lang";

type Inventory = { run: Run; areas: Area[]; districts: Districts; plants: Plant[]; grid: GridFactor[] };

async function loadInventory(): Promise<Inventory> {
  const [overview, districts, plants] = await Promise.all([
    get<Overview>("/passports"),
    get<Districts>("/layers/geojson"),
    get<Plant[]>("/point-sources"),
  ]);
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
    return (
      <main className="message" role="alert">
        <Tortoise pose="lost" />
        <h1>{t("Данные не загрузились", "The data did not load")}</h1>
        <p>
          {t("Сервер не отвечает. Попробуйте через минуту.", "The server is not answering. Try again in a minute.")}
        </p>
        <button type="button" onClick={load}>
          {t("Повторить", "Try again")}
        </button>
      </main>
    );
  if (!inventory) return <Loading />;
  return new URLSearchParams(location.search).get("view") === "recalculate" ? (
    <RecalculatePage {...inventory} />
  ) : (
    <Page {...inventory} />
  );
}

/** Beside the name, or in the menu where the name has no room. */
const Code = () => (
  <a className="code" href={REPO} title="GitHub">
    <FolderGit2 size={16} aria-hidden /> <span>GitHub</span>
  </a>
);

const MAIN = [...FAMILIES, SOURCES_FAMILY];

type TopProps = View & {
  run: Run;
  areas: Area[];
  view?: string;
  families: typeof MAIN;
  cards?: unknown;
  onArea: (code: string) => void;
  onYear: (year: number) => void;
  children?: ReactNode;
};

/** The bar over every page, with links to that page's own `families`. `children` stands before the name. */
/** In the alphabet of the page's language: the API sorts by the English names. */
const options = (areas: Area[]) =>
  areas
    .map(({ unit }) => ({ code: unit.code, name: shortName(unit) }))
    .sort((a, b) => a.name.localeCompare(b.name, LOCALE))
    .map(({ code, name }) => (
      <option key={code} value={code}>
        {name}
      </option>
    ));

function Top({ run, areas, code, year, view = "", families, cards, onArea, onYear, children }: TopProps) {
  const current = useCurrentFamily(families, cards);
  return (
    <header className="top">
      {children}
      <div className="title">
        <strong>{t("Углеродный паспорт", "Carbon passport")}</strong>
        {!run.is_published && <Draft />}
        <Code />
      </div>
      <div className="view">
        <select aria-label={t("Территория", "Area")} value={code} onChange={(e) => onArea(e.target.value)}>
          <option value={REGION}>{areaName(areas.find((a) => a.unit.code === REGION)!.unit)}</option>
          <optgroup label={t("Город", "City")}>{options(areas.filter(({ unit }) => isCity(unit)))}</optgroup>
          <optgroup label={t("Районы", "Districts")}>
            {options(areas.filter(({ unit }) => unit.code !== REGION && !isCity(unit)))}
          </optgroup>
        </select>
        <select aria-label={t("Год", "Year")} value={year} onChange={(e) => onYear(Number(e.target.value))}>
          {areas[0]!.years.map((y) => (
            <option key={y.year}>{y.year}</option>
          ))}
        </select>
      </div>
      <button type="button" className="menu" popoverTarget="menu" aria-label={t("Разделы", "Sections")}>
        <Menu size={18} aria-hidden />
      </button>
      <nav
        id="menu"
        popover="auto"
        aria-label={t("Разделы", "Sections")}
        onClick={(e) => e.currentTarget.hidePopover()}
      >
        {families.map(({ id, name }) => (
          <a key={id} href={`#${id}`} aria-current={current === id || undefined}>
            {name}
          </a>
        ))}
        <Code />
      </nav>
      {!window.SNAPSHOT && (
        <a
          className="lang"
          href={`?${view}area=${code}&year=${year}&lang=${OTHER}`}
          hrefLang={OTHER}
          lang={OTHER}
          aria-label={t("English version", "Русская версия")}
          onClick={() => remember(OTHER)}
        >
          <Globe size={16} aria-hidden /> {t("EN", "РУ")}
        </a>
      )}
    </header>
  );
}

const RECALCULATE = "view=recalculate&";

function RecalculatePage({ run, areas }: Inventory) {
  const [{ code, year }, setView] = useState(() => viewFromAddress(areas));
  const { passport, failed, isOld, retry } = usePassport(code, year);
  useAddressedFamily(!!passport);
  useEffect(
    () => history.replaceState(null, "", `?${RECALCULATE}area=${code}&year=${year}${langQuery}${location.hash}`),
    [code, year],
  );
  const now = areas.find((a) => a.unit.code === code)!.years.find((y) => y.year === year)!;
  return (
    <>
      <Top
        {...{ run, areas, code, year }}
        view={RECALCULATE}
        families={NUMBER_FAMILIES}
        cards={isOld ? undefined : passport}
        onArea={(next) => setView((v) => ({ ...v, code: next }))}
        onYear={(next) => setView((v) => ({ ...v, year: next }))}
      >
        <a className="back" href={`?area=${code}&year=${year}${langQuery}`}>
          <ArrowLeft size={16} aria-hidden /> <span>{t("К карте", "Back to the map")}</span>
        </a>
      </Top>
      {failed ? (
        <main className="message" role="alert">
          <Tortoise pose="lost" />
          <h1>{t("Расчёты не загрузились", "The calculations did not load")}</h1>
          <button type="button" onClick={retry}>
            {t("Повторить", "Try again")}
          </button>
        </main>
      ) : passport && !isOld ? (
        <Recalculate key={`${code} ${year}`} passport={passport} now={now} />
      ) : (
        <main className="recalculate story loading" aria-busy="true">
          <p className="sr-only" role="status">
            {t("Загружаем данные…", "Loading data…")}
          </p>
          <section>
            <i />
            <i />
          </section>
          <section>
            <i />
            <i />
            <i />
            <i />
          </section>
        </main>
      )}
    </>
  );
}

/** The page's own layout, still empty, so nothing jumps when the figures arrive. */
const Loading = () => (
  <>
    <header className="top">
      <strong>{t("Углеродный паспорт", "Carbon passport")}</strong>
      <i className="blank" />
      <i className="blank" />
    </header>
    <main className="page loading" aria-busy="true">
      <div className="map" />
      <div className="story">
        <p className="sr-only" role="status">
          {t("Загружаем данные…", "Loading data…")}
        </p>
        <section>
          <i />
          <i />
          <i />
          <i />
          <i />
          <i />
          <i />
          <i />
        </section>
        <section>
          <i />
          <i />
        </section>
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
  const [strength, setStrength] = useState(1);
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
  const onLayer = (next: string) => {
    setGround(undefined);
    setLayer(next);
  };
  /** Closing a part gives the colours back to the total, and leaves the map layer as it is. */
  const onLeave = (part: string) => setLayer((was) => (was === part ? "total" : was));

  return (
    <>
      <Top {...{ run, areas, code, year, onArea, onYear }} families={MAIN} />
      <main className="page">
        <div className="map">
          <DistrictMap
            {...{ districts, areas, plants, metric, ground, strength, year }}
            selected={code}
            pinned={pinned}
            onSelect={(next) => onArea(next === code ? REGION : next)}
          />
          <Layers
            {...{ ground, strength }}
            metric={layer}
            canFade={!!ground || code === REGION}
            onMetric={onLayer}
            onGround={setGround}
            onStrength={setStrength}
          />
        </div>
        <Story
          {...{ areas, area, plants, grid, metric, year, pinned, onArea, onYear, onPin }}
          isDraft={!run.is_published}
          {...{ onLayer, onLeave }}
        />
      </main>
    </>
  );
}
