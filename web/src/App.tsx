import { BookOpen } from "lucide-react";
import { useEffect, useState } from "react";
import { type Area, type Districts, get, type Overview, type Plant, REGION, type Run } from "./api";
import { DistrictMap } from "./DistrictMap";
import { areaName } from "./format";
import { Info } from "./Info";
import { ELECTRICITY, partMetric, PER_PERSON, TOTAL, TREES } from "./metrics";
import { Story } from "./Story";
import { Tortoise } from "./Tortoise";
import { useActiveSection } from "./useActiveSection";

type Inventory = { run: Run; areas: Area[]; districts: Districts; plants: Plant[] };

async function loadInventory(): Promise<Inventory> {
  const [overview, districts, plants] = await Promise.all([get<Overview>("/passports"), get<Districts>("/layers/geojson"), get<Plant[]>("/point-sources")]);
  return { run: overview.run, areas: overview.units, districts, plants };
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
    return <main className="message" role="alert"><Tortoise pose="lost" /><h1>Данные не загрузились</h1><p>Сервер не ответил. Проверьте, что он запущен и в базе есть хотя бы один расчёт.</p><button type="button" onClick={load}>Попробовать ещё раз</button></main>;
  if (!inventory) return <main className="message" aria-busy="true"><p>Загружаем данные…</p></main>;
  return <Page {...inventory} />;
}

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

function Page({ run, areas, districts, plants }: Inventory) {
  const [{ code, year }, setView] = useState(() => viewFromAddress(areas));
  const [openPart, setOpenPart] = useState("");
  const [perPerson, setPerPerson] = useState(false);
  const section = useActiveSection();
  useEffect(() => {
    if (!window.SNAPSHOT) history.replaceState(null, "", `?area=${code}&year=${year}${location.hash}`);
  }, [code, year]);

  const area = areas.find((a) => a.unit.code === code)!;
  const onArea = (next: string) => setView((v) => ({ ...v, code: next }));
  const onYear = (next: number) => setView((v) => ({ ...v, year: next }));
  const metrics: Record<string, typeof TOTAL> = {
    parts: openPart ? partMetric(openPart) : TOTAL,
    districts: perPerson ? PER_PERSON : TOTAL,
    trees: TREES,
    electricity: ELECTRICITY,
  };
  const metric = metrics[section] ?? TOTAL;

  return (
    <>
      <header className="top">
        <strong>Углеродный паспорт</strong>
        {!run.is_published && <Info about="Что значит «черновик»" className="draft" trigger="Черновик"><p>Эти цифры ещё никто не утвердил. Не используйте их в официальных документах.</p></Info>}
        <select aria-label="Территория" value={code} onChange={(e) => onArea(e.target.value)}>
          {areas.map(({ unit }) => <option key={unit.code} value={unit.code}>{areaName(unit)}</option>)}
        </select>
        <select aria-label="Год" value={year} onChange={(e) => onYear(Number(e.target.value))}>
          {area.years.map((y) => <option key={y.year}>{y.year}</option>)}
        </select>
        <a href="#sources"><BookOpen size={18} aria-hidden /> Источники</a>
      </header>
      <main>
        <div className="map">
          <DistrictMap {...{ districts, areas, plants, metric, year }} selected={code} onSelect={(next) => onArea(next === code ? REGION : next)} />
          <p className="shown" aria-live="polite"><i style={{ background: metric.colour }} />{metric.title}, {year}</p>
        </div>
        <Story {...{ areas, area, plants, year, onArea, onYear, perPerson }} onPerPerson={setPerPerson} onPart={(part, isOpen) => setOpenPart((was) => (isOpen ? part : was === part ? "" : was))} />
      </main>
    </>
  );
}
