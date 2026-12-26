/** Every document and dataset behind the page, and which place in it each number comes from. */
import { ChartColumn, Factory, FileText, type LucideIcon, Map as MapIcon, Satellite, TreePine } from "lucide-react";
import type { Calculation, Component, Step } from "./api";
import { precise } from "./format";
import { partOf } from "./parts";
import { componentName, gasName, perUnit, stepName } from "./words";

export type Source = { id: string; title: string; by: string; about: string; icon: LucideIcon; url: string };
/** The order gives each source its number on the page. */
export const SOURCES: Source[] = [
  { id: "siat", title: "Портал статистики SIAT", by: "Национальный комитет статистики Узбекистана", about: "Открытые таблицы, обновляются каждый год", icon: ChartColumn, url: "https://siat.stat.uz/" },
  { id: "inventory", title: "Национальный кадастр парниковых газов, 1990–2022", by: "Первый двухгодичный доклад Узбекистана о прозрачности, Ташкент, 2024", about: "Коэффициенты и итоги по стране", icon: FileText, url: "https://unfccc.int/sites/default/files/resource/NIR_BTR_kadastrGHG_Uzbekistan_0.pdf" },
  { id: "cement", title: "Базовый уровень выбросов цементной отрасли", by: "CERR и ПРООН в Узбекистане, 2026", about: "Опрос заводов за 2025 год", icon: Factory, url: "https://www.undp.org/sites/g/files/zskgke326/files/2026-09/ghg_baseline_cement_eng.pdf" },
  { id: "kilns", title: "Спутниковые снимки цементных печей", by: "Landsat 8 и 9 (USGS), Sentinel-2 (Copernicus), Climate TRACE", about: "По теплу и кучам угля видно, когда печь работала и на чём", icon: Satellite, url: "https://planetarycomputer.microsoft.com/" },
  { id: "forest", title: "Карты леса", by: "Hansen, Мэрилендский университет; ESA WorldCover", about: "Где стоит лес и где его не стало", icon: TreePine, url: "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html" },
  { id: "land", title: "Снимки Sentinel-2 и карта земного покрова", by: "Copernicus; Esri и Impact Observatory", about: "Фон карты и показатели зелени", icon: Satellite, url: "https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED" },
  { id: "osm", title: "OpenStreetMap", by: "Участники OpenStreetMap, ODbL; плитки OpenFreeMap и OpenMapTiles", about: "Дороги, города, озёра и заповедники на карте", icon: MapIcon, url: "https://www.openstreetmap.org/copyright" },
  { id: "borders", title: "Границы районов", by: "OCHA и ФАО, 2026, CC BY-IGO", about: "До официальных границ из кадастра", icon: MapIcon, url: "https://data.humdata.org/dataset/cod-ab-uzb" },
];
export const sourceNumber = (id: string) => SOURCES.findIndex((s) => s.id === id) + 1;

/** One number's origin: the source, the place in it, and what was taken from there. */
export type Cite = { source: string; place: string; what: string; url?: string; isDefault?: boolean };

const TABLES: Record<number, string> = {
  246: "Население", 1243: "Доля жилья с газом", 2033: "Крупный рогатый скот", 2034: "Коровы", 2035: "Овцы и козы", 2036: "Лошади", 2043: "Площадь садов",
  2684: "Отпуск электроэнергии", 2760: "Посевы на орошаемых землях", 3549: "Легковые машины", 3728: "Отпуск природного газа", 3729: "Отпуск сжиженного газа",
  3902: "Производство цемента", 4781: "Молоко по районам, 2026", 4783: "Скот на мясо по районам, 2026",
};
const table = (id: number): Cite => ({ source: "siat", place: `таблица ${id}`, what: TABLES[id] ?? "", url: `https://api.siat.stat.uz/media/uploads/sdmx/sdmx_data_${id}.csv` });
const page = (place: string, what: string): Cite => ({ source: "inventory", place, what });
const INVENTORY: Record<string, string> = { road: "табл. 3.23, с. 62", household_landfill: "табл. 7.4, с. 206", household_wastewater: "табл. 7.16, с. 217", fertiliser: "табл. 5.24, с. 167" };

function fileCite(file: string, subsector: string, what?: string): Cite {
  if (file.startsWith("siat_")) return table(Number(file.match(/\d+/)![0]));
  if (file.startsWith("national_inventory")) return page(INVENTORY[subsector] ?? "", what ?? `${componentName(subsector)}: итог по стране`);
  if (file.startsWith("cement_survey")) return { source: "cement", place: "табл. 4.2", what: what ?? "Выпуск и выбросы каждого завода" };
  if (file.startsWith("cement_kiln")) return { source: "kilns", place: "2015–2024", what: what ?? "Годы работы, топливо и выпуск печей" };
  return { source: "forest", place: "GFC 2025 v1.13, WorldCover 2021", what: "Маска леса и потери леса" };
}
/** The files that a component's quantity comes from. */
export const inputCites = ({ subsector, files }: Component): Cite[] => files.map((f) => fileCite(f.source_key, subsector));

/** Where one number of a calculation stands. A number worked out from other rows has no source of its own. */
export function stepCites({ name, file, source_ref, is_default }: Step, subsector: string): Cite[] {
  if (file) return [fileCite(file, subsector, stepName(name))];
  if (!source_ref) return [];
  return [{ ...reference(source_ref), what: stepName(name), isDefault: is_default }];
}

/** Where the rule for sharing between districts comes from. */
export function shareCites(rule: string): Cite[] {
  if (rule.startsWith("livestock")) return [table(4783)];
  if (rule.startsWith("milk")) return [table(4781)];
  if (rule.startsWith("fruit")) return [table(2043)];
  if (rule.startsWith("sown")) return [table(2760)];
  return rule.includes("gas") ? [table(246), table(1243)] : [table(246)];
}

/** «Table 3.21 p. 60, range p. 61» becomes «табл. 3.21, с. 60». */
function placeOf(reference: string): string {
  const [, kind, id] = reference.match(/(Table|section) ([\d.]+\d)/) ?? [];
  const [, first] = reference.match(/pp?\. ([\d-]+)/) ?? [];
  return [id && `${kind === "Table" ? "табл." : "раздел"} ${id}`, first && `с. ${first.replace("-", "–")}`].filter(Boolean).join(", ");
}
/** A factor of 0.061 t reads better as 61 kg. */
export const kilograms = (tonnes: number) => (tonnes < 1 ? `${precise(tonnes * 1000)}\u00a0кг` : `${precise(tonnes)} т`);

const reference = (ref: string) => {
  if (ref.startsWith("CERR/UNDP")) return { source: "cement", place: "табл. 4.2, значение по умолчанию" };
  if (ref.startsWith("CERR")) return { source: "cement", place: "по данным МЭА, 2024" };
  return { source: "inventory", place: `${ref.includes("1990-2021") ? "издание 1990–2021, " : ""}${placeOf(ref)}` };
};

export function factorCites(subsector: string, { factor, gas }: Calculation): Cite[] {
  if (!factor) return [];
  const what = `${componentName(subsector).replace(":", ",")}: ${kilograms(factor.value)} ${gasName(gas)} ${perUnit(subsector, factor.unit)}`;
  return [{ ...reference(factor.source_ref), what, isDefault: factor.is_placeholder_default }];
}
export const warmingCite = (gas: string, gwp: number): Cite => page("табл. 1.7, с. 31", `${gas.startsWith("CH4") ? "Метан" : "N₂O"} греет в ${gwp} раз сильнее CO₂ (МГЭИК, Пятый доклад)`);

/** Everything one component rests on. */
export const citesOf = (c: Component): Cite[] => [
  ...inputCites(c),
  ...c.calculations.flatMap((k) => [...[...k.quantity, ...k.rate].flatMap((s) => stepCites(s, c.subsector)), ...(k.shared_by ? shareCites(k.shared_by) : []), ...factorCites(c.subsector, k), ...(k.gwp100 && k.gwp100 > 1 ? [warmingCite(k.gas, k.gwp100)] : [])]),
];

export type Use = Source & { number: number; cites: Cite[]; share: number; parts: string[]; copied?: string };
/** What was taken from each source for one passport. A component of direct emissions counts for the first source of its quantity. */
export function usesOf(components: Component[]): Use[] {
  const emitted = (of: Component[]) => of.reduce((sum, c) => sum + (c.scope === "scope_1" ? c.tco2e : 0), 0);
  return SOURCES.map((source, i) => {
    const users = components.filter((c) => c.tco2e !== 0 && citesOf(c).some((k) => k.source === source.id));
    const cites = new Map(users.flatMap(citesOf).filter((k) => k.source === source.id).map((k) => [k.place + k.what, k]));
    const main = users.filter((c) => inputCites(c)[0]?.source === source.id);
    return {
      ...source,
      number: i + 1,
      cites: [...cites.values()],
      share: emitted(main) / emitted(components),
      parts: [...new Set(users.map(partOf))],
      copied: main[0]?.files[0]?.retrieved_at,
    };
  });
}
