export const REPO = "https://github.com/unnobatroo/jizzakh-carbon-passport";

/** Every document and dataset behind the page, and which place in it each number comes from. */
import { ChartColumn, Factory, FileText, type LucideIcon, Map as MapIcon, Satellite, Scale, TreePine, Zap } from "lucide-react";
import type { Calculation, Component, Plant, Step } from "./api";
import { precise } from "./format";
import { partOf } from "./parts";
import { componentName, gasName, names, perUnit, stepName } from "./words";
import { LANG, t } from "./lang";

const INVENTORY_FILE = `https://unfccc.int/sites/default/files/resource/${t("NIR_BTR_kadastrGHG_Uzbekistan_0", "NIR_BTR_kadastrGHG_Uzbekistan_27_10_2025_final_eng")}.pdf`;
const CEMENT_FILE = `https://www.undp.org/sites/g/files/zskgke326/files/2026-09/ghg_baseline_cement_${t("rus", "eng")}.pdf`;
const LANDSAT = "https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2";
const HANSEN = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html";

export type Source = { id: string; title: string; by: string; about: string; icon: LucideIcon; url: string };
export const SOURCES: Source[] = [
  { id: "siat", title: t("Портал SIAT", "SIAT portal"), by: t("Национальный комитет статистики Узбекистана", "National Statistics Committee of Uzbekistan"), about: t("Таблицы по области и районам", "Tables by region and district. The site opens in Uzbek and has an English version in its menu"), icon: ChartColumn, url: "https://siat.stat.uz/" },
  { id: "inventory", title: t("Кадастр парниковых газов, 1990–2022", "Greenhouse gas inventory, 1990–2022"), by: t("Первый двухгодичный доклад Узбекистана, 2024", "First Biennial Transparency Report of Uzbekistan, 2024"), about: t("Коэффициенты и итоги страны", "Factors and national totals"), icon: FileText, url: INVENTORY_FILE },
  { id: "cement", title: t("Выбросы цементной отрасли", "Cement industry emissions"), by: t("CERR и ПРООН в Узбекистане, 2026", "CERR and UNDP Uzbekistan, 2026"), about: t("Опрос заводов за 2025 год", "Survey of plants for 2025"), icon: Factory, url: CEMENT_FILE },
  { id: "kilns", title: t("Снимки цементных печей", "Images of cement kilns"), by: t("Landsat 8 и 9 (USGS), Sentinel-2 (Copernicus), VIIRS (NASA FIRMS), Climate TRACE", "Landsat 8 and 9 (USGS), Sentinel-2 (Copernicus), VIIRS (NASA FIRMS), Climate TRACE"), about: t("Годы работы печей и топливо", "Years the kilns ran, and their fuel"), icon: Satellite, url: LANDSAT },
  { id: "grid", title: t("CO₂ электростанций и выработка", "CO₂ of power plants, and generation"), by: "Climate TRACE v7; Ember, 2026. CC BY 4.0", about: t("CO₂ в сети за 2024 и 2025 годы", "Grid CO₂ in 2024 and 2025"), icon: Zap, url: "https://ember-energy.org/data/yearly-electricity-data/" },
  { id: "forest", title: t("Карты леса", "Forest maps"), by: t("Hansen, Мэрилендский университет; ESA WorldCover", "Hansen, University of Maryland; ESA WorldCover"), about: t("Площадь леса и потери", "Forest area and losses"), icon: TreePine, url: HANSEN },
  { id: "land", title: t("Sentinel-2 и карта земного покрова", "Sentinel-2 and a land cover map"), by: t("Copernicus; Esri и Impact Observatory", "Copernicus; Esri and Impact Observatory"), about: t("Фон карты, слой земного покрова, зелёный покров", "Map background, land cover layer, green cover"), icon: Satellite, url: `https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED?hl=${LANG}` },
  { id: "osm", title: "OpenStreetMap", by: t("Участники OpenStreetMap, ODbL; плитки OpenFreeMap и OpenMapTiles", "OpenStreetMap contributors, ODbL; tiles by OpenFreeMap and OpenMapTiles"), about: t("Дороги, города, озёра, заповедники, свалки, кирпичные заводы", "Roads, towns, lakes, nature reserves, dumps, brick works"), icon: MapIcon, url: `https://www.openstreetmap.org/copyright/${LANG}` },
  { id: "law", title: t("Закон № ЗРУ-1073", "Law No. O‘RQ-1073"), by: t("Lex.uz, 7 июля 2025", "Lex.uz, 7 July 2025. In Russian"), about: t("Об ограничении выбросов парниковых газов", "On limiting greenhouse gas emissions"), icon: Scale, url: "https://lex.uz/ru/docs/7618153" },
  { id: "borders", title: t("Границы районов", "District boundaries"), by: t("OCHA и ФАО, 2026, CC BY-IGO", "OCHA and FAO, 2026, CC BY-IGO"), about: t("Временные, до границ из кадастра", "Temporary, until the cadastre provides its own"), icon: MapIcon, url: "https://data.humdata.org/dataset/cod-ab-uzb" },
];

/** Read beside the figures, never put into them. */
export const CHECKS: Pick<Source, "title" | "about" | "url">[] = [
  { title: "Climate TRACE", about: t("где искать заводы", "where to look for plants"), url: "https://climatetrace.org/data" },
  { title: "NASA FIRMS", about: t("работает ли печь: тепло по ночам", "whether a kiln runs: heat at night"), url: "https://firms.modaps.eosdis.nasa.gov/map/" },
  { title: "CTrees", about: t("запас углерода в лесу", "carbon stock in forests"), url: "https://ctrees.org/" },
  { title: "ESA CCI Biomass", about: t("запас углерода в лесу", "carbon stock in forests"), url: "https://climate.esa.int/en/projects/biomass/" },
];

/** One number's origin: the source, the place in it with a link straight there, and what was taken. */
export type Cite = { source: string; place: string; what: string; url: string; isDefault?: boolean };

export const siatTable = (id: number): Cite => ({ source: "siat", place: `${t("таблица", "table")} ${id}`, what: names.tables[String(id) as keyof typeof names.tables] ?? "", url: `https://api.siat.stat.uz/media/uploads/sdmx/sdmx_data_${id}.csv` });
/** The UN climate site blocks programs, so the link opens the file and the text gives the printed page. */
export const page = (place: string, what: string): Cite => ({ source: "inventory", place, what, url: INVENTORY_FILE });
/** The survey's table of plants, on its page of the file. */
export const plantTable = (what: string, note = ""): Cite => ({ source: "cement", place: `${t("табл. 4.2, с. 21", "Table 4.2, p. 17")}${note}`, what, url: `${CEMENT_FILE}#page=${t(21, 17)}` });
/** Without a plant, the Landsat archive. With one, the satellite pictures of its site. */
export const kilnImages = (what: string, place: string, plant?: Plant): Cite => ({ source: "kilns", place, what, url: plant ? `https://browser.dataspace.copernicus.eu/?zoom=14&lat=${plant.lat}&lng=${plant.lon}` : LANDSAT });
export const gridCite = (place: string, what: string): Cite => ({ source: "grid", place, what, url: "https://ember-energy.org/data/yearly-electricity-data/" });
const INVENTORY: Record<string, string> = { road: t("табл. 3.23, с. 62", "Table 3.23"), household_landfill: t("табл. 7.4, с. 206", "Table 7.4"), household_wastewater: t("табл. 7.16, с. 217", "Table 7.16"), fertiliser: t("табл. 5.24, с. 167", "Table 5.24") };

function fileCite(file: string, subsector: string, what?: string): Cite {
  if (file.startsWith("siat_")) return siatTable(Number(file.match(/\d+/)![0]));
  if (file.startsWith("national_inventory")) return page(INVENTORY[subsector] ?? "", what ?? `${componentName(subsector)}: ${t("итог по стране", "national total")}`);
  if (file.startsWith("cement_survey")) return plantTable(what ?? t("Выпуск и выбросы каждого завода", "Output and emissions of each plant"));
  if (file.startsWith("cement_kiln")) return kilnImages(what ?? t("Годы работы, топливо и выпуск печей", "Years, fuel and output of the kilns"), "2015–2024");
  return { source: "forest", place: "GFC 2025 v1.13, WorldCover 2021", what: t("Маска леса и потери леса", "Forest mask and forest loss"), url: HANSEN };
}
/** Fuel and waste of the country are shared by these counts, so the count itself comes from here. */
const COUNTS: Record<string, number> = { road: 3549, household_landfill: 246, household_wastewater: 246 };
export const countCites = (c: Component): Cite[] => (COUNTS[c.subsector] ? [siatTable(COUNTS[c.subsector]!)] : inputCites(c));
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
  if (rule.startsWith("livestock")) return [siatTable(4783)];
  if (rule.startsWith("milk")) return [siatTable(4781)];
  if (rule.startsWith("fruit")) return [siatTable(2043)];
  if (rule.startsWith("sown")) return [siatTable(2038), siatTable(2039), siatTable(2041), siatTable(351)];
  return rule.includes("gas") ? [siatTable(246), siatTable(1243)] : [siatTable(246)];
}

/** «Table 3.21 p. 60, range p. 61» becomes «табл. 3.21, с. 60». The English edition has other page numbers, so there only the table is named. */
function placeOf(reference: string): string {
  const [, kind, id] = reference.match(/(Table|section) ([\d.]+\d)/) ?? [];
  const [, first] = reference.match(/pp?\. ([\d-]+)/) ?? [];
  if (LANG === "en") return reference.includes("p. 182") ? "section 6.3.1" : id ? `${kind} ${id}` : ""; // the 29 m³/ha of p. 182
  return [id && `${kind === "Table" ? "табл." : "раздел"} ${id}`, first && `с. ${first.replace("-", "–")}`].filter(Boolean).join(", ");
}
/** A factor of 0.061 t reads better as 61 kg. */
export const kilograms = (tonnes: number) => (tonnes < 1 ? `${precise(tonnes * 1000)}\u00a0${t("кг", "kg")}` : `${precise(tonnes)} ${t("т", "t")}`);

/** The UN site has replaced the file of the earlier edition, so the link opens the record it was filed under. */
const EARLIER = "https://unfccc.int/documents/640099";
const reference = (ref: string): Omit<Cite, "what" | "isDefault"> => {
  if (ref.startsWith("Climate TRACE")) return gridCite(t("CO₂ электростанций ÷ выработка", "CO₂ of power plants ÷ generation"), "");
  if (ref.startsWith("CERR/UNDP")) return plantTable("", ref.includes("default") ? t(", значение по умолчанию", ", default value") : "");
  if (ref.startsWith("CERR")) return { source: "cement", place: ref.includes("IEA") ? t("с. 10, по данным МЭА", "p. 9, from the IEA") : t("с. 10, коэффициент МГЭИК", "p. 9, IPCC default"), url: `${CEMENT_FILE}#page=${t(10, 9)}` };
  if (ref.includes("value from IPCC")) return { source: "inventory", place: t("МГЭИК 2006, т. 2, табл. 2.5; диапазон из кадастра, с. 61", "IPCC 2006, Vol. 2, Table 2.5; range from the inventory"), url: "https://www.ipcc-nggip.iges.or.jp/public/2006gl/vol2.html" };
  const isEarlier = ref.includes("1990-2021");
  return { source: "inventory", place: `${isEarlier ? t("издание 1990–2021, снятое с сайта, ", "1990–2021 edition, since taken down, ") : ""}${placeOf(ref)}`, url: isEarlier ? EARLIER : INVENTORY_FILE };
};

export function factorCites(subsector: string, { factor, gas }: Calculation): Cite[] {
  if (!factor) return [];
  const what = `${componentName(subsector).replace(":", ",")}: ${kilograms(factor.value)} ${gasName(gas)} ${perUnit(subsector, factor.unit)}`;
  return [{ ...reference(factor.source_ref), what, isDefault: factor.is_placeholder_default }];
}
export const warmingCite = (gas: string, gwp: number): Cite => page(t("табл. 1.7, с. 31", "Table 1.7, p. 29"), `${t("ПГП", "GWP")} ${gas.startsWith("CH4") ? "CH₄" : "N₂O"}: ${gwp} (${t("МГЭИК, Пятый доклад", "IPCC, Fifth Assessment Report")})`);

/** Everything one component rests on. */
export const citesOf = (c: Component): Cite[] => [
  ...inputCites(c),
  ...c.calculations.flatMap((k) => [...[...k.quantity, ...k.rate].flatMap((s) => stepCites(s, c.subsector)), ...(k.shared_by ? shareCites(k.shared_by) : []), ...factorCites(c.subsector, k), ...(k.gwp100 && k.gwp100 > 1 ? [warmingCite(k.gas, k.gwp100)] : [])]),
];

export type Use = Source & { cites: Cite[]; parts: string[]; copied?: string };
/** What was taken from each source for one passport. */
export function usesOf(components: Component[]): Use[] {
  return SOURCES.map((source) => {
    const users = components.filter((c) => c.tco2e !== 0 && citesOf(c).some((k) => k.source === source.id));
    const cites = new Map(users.flatMap(citesOf).filter((k) => k.source === source.id).map((k) => [k.place + k.what, k]));
    const main = users.filter((c) => inputCites(c)[0]?.source === source.id);
    return {
      ...source,
      cites: [...cites.values()],
      parts: [...new Set(users.map(partOf))],
      copied: main[0]?.files[0]?.retrieved_at,
    };
  });
}
