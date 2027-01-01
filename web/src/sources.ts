export const REPO = "https://github.com/unnobatroo/jizzakh-co2";

/** Every document and dataset behind the page, and which place in it each number comes from. */
import {
  ChartColumn,
  Factory,
  FileText,
  type LucideIcon,
  Map as MapIcon,
  Satellite,
  TreePine,
  Zap,
} from "lucide-react";
import type { Calculation, Component, Plant, Step } from "./api";
import { precise } from "./format";
import { LANG, t } from "./lang";
import { partOf } from "./parts";
import { componentName, gasName, names, perUnit, stepName } from "./words";

const INVENTORY_FILE = `https://unfccc.int/sites/default/files/resource/${t("NIR_BTR_kadastrGHG_Uzbekistan_0", "NIR_BTR_kadastrGHG_Uzbekistan_27_10_2025_final_eng")}.pdf`;
const CEMENT_FILE = `https://www.undp.org/sites/g/files/zskgke326/files/2026-09/ghg_baseline_cement_${t("rus", "eng")}.pdf`;
const LANDSAT = "https://planetarycomputer.microsoft.com/dataset/landsat-c2-l2";
const EMBER = "https://ember-energy.org/data/yearly-electricity-data/";
const HANSEN = "https://storage.googleapis.com/earthenginepartners-hansen/GFC-2025-v1.13/download.html";

export type Source = { id: string; title: string; by: string; about?: string; icon: LucideIcon; url: string };
export const SOURCES: Source[] = [
  {
    id: "siat",
    title: t("Портал SIAT", "SIAT portal"),
    by: t("Национальный комитет статистики Узбекистана", "National Statistics Committee of Uzbekistan"),
    about: t("", "The site opens in Uzbek. Its menu has an English version"),
    icon: ChartColumn,
    url: "https://siat.stat.uz/",
  },
  {
    id: "inventory",
    title: t("Кадастр парниковых газов, 1990–2022", "Greenhouse gas inventory, 1990–2022"),
    by: t("Первый двухгодичный доклад Узбекистана, 2024", "First Biennial Transparency Report of Uzbekistan, 2024"),
    icon: FileText,
    url: INVENTORY_FILE,
  },
  {
    id: "cement",
    title: t("Выбросы цементной отрасли", "Cement industry emissions"),
    by: t("CERR и ПРООН в Узбекистане, 2026", "CERR and UNDP Uzbekistan, 2026"),
    about: t("Опрос заводов за 2025 год", "Survey of plants for 2025"),
    icon: Factory,
    url: CEMENT_FILE,
  },
  {
    id: "kilns",
    title: t("Снимки цементных печей", "Images of cement kilns"),
    by: t(
      "Landsat 8 и 9 (USGS), Sentinel-2 (Copernicus), VIIRS (NASA FIRMS), Climate TRACE",
      "Landsat 8 and 9 (USGS), Sentinel-2 (Copernicus), VIIRS (NASA FIRMS), Climate TRACE",
    ),
    about: t("Годы работы печей и топливо", "Years the kilns ran, and their fuel"),
    icon: Satellite,
    url: LANDSAT,
  },
  {
    id: "grid",
    title: t("CO₂ электростанций и выработка", "CO₂ of power plants, and generation"),
    by: "Climate TRACE v7; Ember, 2026. CC BY 4.0",
    icon: Zap,
    url: EMBER,
  },
  {
    id: "forest",
    title: t("Карты леса", "Forest maps"),
    by: t("Hansen, Мэрилендский университет; ESA WorldCover", "Hansen, University of Maryland; ESA WorldCover"),
    icon: TreePine,
    url: HANSEN,
  },
  {
    id: "land",
    title: t("Sentinel-2 и карта земного покрова", "Sentinel-2 and a land cover map"),
    by: t("Copernicus; Esri и Impact Observatory", "Copernicus; Esri and Impact Observatory"),
    icon: Satellite,
    url: `https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED?hl=${LANG}`,
  },
  {
    id: "osm",
    title: "OpenStreetMap",
    by: t(
      "Участники OpenStreetMap, ODbL; плитки OpenFreeMap и OpenMapTiles",
      "OpenStreetMap contributors, ODbL; tiles by OpenFreeMap and OpenMapTiles",
    ),
    about: t(
      "Дороги, города, озёра, заповедники, свалки, кирпичные заводы",
      "Roads, towns, lakes, nature reserves, dumps, brick works",
    ),
    icon: MapIcon,
    url: `https://www.openstreetmap.org/copyright/${LANG}`,
  },
  {
    id: "borders",
    title: t("Границы районов", "District boundaries"),
    by: t("OCHA и ФАО, 2026, CC BY-IGO", "OCHA and FAO, 2026, CC BY-IGO"),
    about: t("Временные, до границ из кадастра", "Temporary, until the cadastre provides its own"),
    icon: MapIcon,
    url: "https://data.humdata.org/dataset/cod-ab-uzb",
  },
];

/** Read beside the figures, never put into them. */
export const CHECKS: Pick<Source, "title" | "about" | "url">[] = [
  {
    title: "CTrees",
    about: t("запас углерода в лесу", "carbon stock in forests"),
    url: "https://ctrees.org/data/land-carbon-data",
  },
  {
    title: "ESA CCI Biomass v7",
    about: t("запас углерода в лесу", "carbon stock in forests"),
    url: "https://catalogue.ceda.ac.uk/uuid/6429d1aafe1e43b9b414e4a5a7f8b903/",
  },
];

/** One number's origin: the source, the place in it with a link straight there, and what was taken. */
export type Cite = { source: string; place: string; what: string; url: string; isDefault?: boolean };

export const siatTable = (id: number): Cite => ({
  source: "siat",
  place: `${t("таблица", "table")} ${id}`,
  what: names.tables[String(id) as keyof typeof names.tables] ?? "",
  url: `https://api.siat.stat.uz/media/uploads/sdmx/sdmx_data_${id}.csv`,
});
/** Where each table and section of the inventory stands: the printed page of the Russian and of the English edition. */
const PAGES: Record<string, [ru: number, en: number]> = {
  "1.7": [30, 29],
  "3.7": [47, 45],
  "3.21": [60, 59],
  "3.22": [61, 60],
  "3.23": [62, 61],
  "3.46": [84, 83],
  "4.3.2": [96, 95],
  "5.4.1": [153, 151],
  "5.14": [156, 154],
  "5.16": [158, 156],
  "5.18": [159, 157],
  "5.23": [166, 164],
  "5.24": [167, 164],
  "5.26": [169, 166],
  "5.29": [170, 167],
  "6.3.1": [182, 178],
  "6.3.2": [195, 190],
  "6.10": [187, 182],
  "7.4": [206, 201],
  "7.16": [217, 211],
};
/** A table («3.21») or a section («5.4.1») of the inventory, opened at its page. The Russian file has one page more in front. */
export function inInventory(id: string, what: string): Cite {
  const printed = t(...PAGES[id]!);
  const kind = id.split(".").length === 2 ? t("табл.", "Table") : t("раздел", "section");
  return {
    source: "inventory",
    place: `${kind} ${id}, ${t("с.", "p.")} ${printed}`,
    what,
    url: `${INVENTORY_FILE}#page=${t(printed + 1, printed)}`,
  };
}
/** The survey's table of plants, on its page of the file. */
export const plantTable = (what: string, note = ""): Cite => ({
  source: "cement",
  place: `${t("табл. 4.2, с. 21", "Table 4.2, p. 17")}${note}`,
  what,
  url: `${CEMENT_FILE}#page=${t(21, 17)}`,
});
/** Our own table: for each plant and year, when the kiln ran, on what fuel, and the evidence. */
export const kilnYears = (what: string): Cite => ({
  source: "kilns",
  place: t("таблица по годам, 2015–2024", "table by year, 2015–2024"),
  what,
  url: `${REPO}/blob/main/data/snapshots/cement_kiln_history.csv`,
});
/** The Sentinel-2 picture of a place on one day. */
export const sentinelImage = (what: string, place: string, day: string, { lat, lon }: Plant): Cite => ({
  source: "kilns",
  place,
  what,
  url: `https://browser.dataspace.copernicus.eu/?zoom=15&lat=${lat}&lng=${lon}&themeId=DEFAULT-THEME&datasetId=S2_L2A_CDAS&fromTime=${day}T00:00:00.000Z&toTime=${day}T23:59:59.999Z&layerId=1_TRUE_COLOR`,
});
const plantsCO2 = (year: number): Cite => ({
  source: "grid",
  place: `Climate TRACE, ${year}`,
  what: t("CO₂ электростанций страны", "CO₂ of the country’s power plants"),
  url: `https://api.climatetrace.org/v7/sources/emissions?gadmId=UZB&year=${year}&subsectors=electricity-generation&gas=co2`,
});
/** Grid CO₂ is worked out from two sources: CO₂ of the power plants over what they generated. */
export const gridCites = (...years: number[]): Cite[] => [
  ...years.map(plantsCO2),
  { source: "grid", place: "Ember", what: t("Выработка электричества", "Electricity generated"), url: EMBER },
];
/** The survey's own figure for the grid, 0.569. */
export const surveyGrid = (what: string): Cite => ({
  source: "cement",
  place: t("с. 10, по данным МЭА", "p. 9, from the IEA"),
  what,
  url: `${CEMENT_FILE}#page=${t(10, 9)}`,
});
const INVENTORY: Record<string, string> = {
  road: "3.23",
  household_landfill: "7.4",
  household_wastewater: "7.16",
  fertiliser: "5.24",
};
const FOREST: Cite[] = [
  {
    source: "forest",
    place: "GFC 2025 v1.13",
    what: t("Сомкнутость крон и потери леса", "Canopy cover and forest loss"),
    url: HANSEN,
  },
  {
    source: "forest",
    place: "ESA WorldCover 2021",
    what: t("Где растут деревья", "Where trees grow"),
    url: "https://planetarycomputer.microsoft.com/dataset/esa-worldcover",
  },
];
/** Behind the map itself, so no figure points to them. */
const MAP_LAYERS: Cite[] = [
  {
    source: "land",
    place: t("архив Sentinel-2 на AWS", "Sentinel-2 archive on AWS"),
    what: t("Фон карты", "Map background"),
    url: "https://registry.opendata.aws/sentinel-2-l2a-cogs/",
  },
  {
    source: "land",
    place: t("карта Esri и Impact Observatory", "map by Esri and Impact Observatory"),
    what: t("Земной покров", "Land cover"),
    url: "https://registry.opendata.aws/io-lulc/",
  },
  {
    source: "land",
    place: "Google Earth Engine",
    what: t("Зелёный покров", "Green cover"),
    url: `https://developers.google.com/earth-engine/datasets/catalog/COPERNICUS_S2_SR_HARMONIZED?hl=${LANG}`,
  },
];

function fileCites(file: string, subsector: string, what?: string): Cite[] {
  if (file.startsWith("siat_")) return [siatTable(Number(file.match(/\d+/)![0]))];
  if (file.startsWith("national_inventory"))
    return [
      inInventory(
        INVENTORY[subsector]!,
        what ?? `${componentName(subsector)}: ${t("итог по стране", "national total")}`,
      ),
    ];
  if (file.startsWith("cement_survey"))
    return [plantTable(what ?? t("Выпуск и выбросы каждого завода", "Output and emissions of each plant"))];
  if (file.startsWith("cement_kiln"))
    return [kilnYears(what ?? t("Годы работы, топливо и выпуск печей", "Years, fuel and output of the kilns"))];
  return FOREST;
}
/** Fuel and waste of the country are shared by these counts, so the count itself comes from here. */
const COUNTS: Record<string, number> = { road: 3549, household_landfill: 246, household_wastewater: 246 };
export const countCites = (c: Component): Cite[] =>
  COUNTS[c.subsector] ? [siatTable(COUNTS[c.subsector]!)] : inputCites(c);
/** The files that a component's quantity comes from. */
export const inputCites = ({ subsector, files }: Component): Cite[] =>
  files.flatMap((f) => fileCites(f.source_key, subsector));

/** Where one number of a calculation stands. A number worked out from other rows has no source of its own. */
export function stepCites({ name, year, file, source_ref, is_default }: Step, subsector: string): Cite[] {
  if (file) return fileCites(file, subsector, stepName(name));
  if (!source_ref) return [];
  return reference(source_ref, stepName(name), is_default, year);
}

/** Where the rule for sharing between districts comes from. */
export function shareCites(rule: string): Cite[] {
  if (rule.startsWith("livestock")) return [siatTable(4783)];
  if (rule.startsWith("milk")) return [siatTable(4781)];
  if (rule.startsWith("fruit")) return [siatTable(2043)];
  if (rule.startsWith("sown")) return [siatTable(2038), siatTable(2039), siatTable(2041), siatTable(351)];
  return rule.includes("gas") ? [siatTable(246), siatTable(1243)] : [siatTable(246)];
}

/** A factor of 0.061 t reads better as 61 kg. */
export const kilograms = (tonnes: number) =>
  tonnes < 1 ? `${precise(tonnes * 1000)}\u00a0${t("кг", "kg")}` : `${precise(tonnes)} ${t("т", "t")}`;

/** The database names a source in words. This finds the place in it. */
function reference(ref: string, what: string, isDefault: boolean, year?: number): Cite[] {
  const cites = (): Cite[] => {
    if (ref.startsWith("Climate TRACE")) return gridCites(year!); // electricity always has a quantity with its year
    if (ref.startsWith("CERR/UNDP"))
      return [plantTable(what, ref.includes("default") ? t(", значение по умолчанию", ", default value") : "")];
    if (ref.startsWith("CERR")) return [surveyGrid(what)];
    if (ref.includes("value from IPCC"))
      return [
        {
          source: "inventory",
          place: t("МГЭИК 2006, т. 2, табл. 2.5", "IPCC 2006, Vol. 2, Table 2.5"),
          what,
          url: "https://www.ipcc-nggip.iges.or.jp/wp-content/uploads/2026/02/V2_2_Ch2_Stationary_Combustion.pdf#page=23",
        },
      ];
    if (ref.includes("1990-2021")) return [inInventory("3.7", what)]; // the heat content is the same in the current edition, and the earlier one is gone
    if (ref.includes("p. 182"))
      return [
        inInventory("6.3.1", t("Запас древесины, 29 м³/га", "Wood stock, 29 m³/ha")),
        inInventory("6.10", t("Пересчёт древесины в углерод", "From wood to carbon")),
      ];
    return [inInventory(ref.match(/(?:Table|section) ([\d.]+\d)/)![1]!, what)];
  };
  return cites().map((c) => ({ ...c, isDefault }));
}

export function factorCites(subsector: string, { factor, gas, quantity }: Calculation): Cite[] {
  if (!factor) return [];
  const what = `${componentName(subsector).replace(":", ",")}: ${kilograms(factor.value)} ${gasName(gas)} ${perUnit(subsector, factor.unit)}`;
  return reference(factor.source_ref, what, factor.is_placeholder_default, quantity[0]?.year);
}
export const warmingCite = (gas: string, gwp: number): Cite =>
  inInventory(
    "1.7",
    `${t("ПГП", "GWP")} ${gas.startsWith("CH4") ? "CH₄" : "N₂O"}: ${gwp} (${t("МГЭИК, Пятый доклад", "IPCC, Fifth Assessment Report")})`,
  );

/** Everything one component rests on. */
export const citesOf = (c: Component): Cite[] => [
  ...inputCites(c),
  ...c.calculations.flatMap((k) => [
    ...[...k.quantity, ...k.rate].flatMap((s) => stepCites(s, c.subsector)),
    ...(k.shared_by ? shareCites(k.shared_by) : []),
    ...factorCites(c.subsector, k),
    ...(k.gwp100 && k.gwp100 > 1 ? [warmingCite(k.gas, k.gwp100)] : []),
  ]),
];

export type Use = Source & { cites: Cite[]; parts: string[]; copied?: string };
/** What was taken from each source for one passport. */
export function usesOf(components: Component[]): Use[] {
  return SOURCES.map((source) => {
    const users = components.filter((c) => c.tco2e !== 0 && citesOf(c).some((k) => k.source === source.id));
    const cites = new Map(
      users
        .flatMap(citesOf)
        .concat(MAP_LAYERS)
        .filter((k) => k.source === source.id)
        .map((k) => [k.place + k.what, k]),
    );
    const main = users.filter((c) => inputCites(c)[0]?.source === source.id);
    return {
      ...source,
      cites: [...cites.values()],
      parts: [...new Set(users.map(partOf))],
      copied: main[0]?.files[0]?.retrieved_at,
    };
  });
}
