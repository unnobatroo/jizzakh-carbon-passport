/** Readable wording for the codes and English notes that the API stores. */
import { t } from "./lang";
import en from "./names.en.json";
import ru from "./names.ru.json";

export const names = t(ru, en);

/** The workbook uses the same names. */
export const componentName = (subsector: string): string =>
  names.components[subsector as keyof typeof names.components] ?? subsector;
export const stepName = (step: string): string => names.steps[step as keyof typeof names.steps] ?? step;
export const unitName = (unit: string): string => names.units[unit as keyof typeof names.units] ?? unit;

/** How a step is joined to the one before it. */
export const SIGNS = { x: "×", "/": "÷", "+": "+", "-": "−", min: "≤" };

const ANIMALS: Record<string, string> = {
  dairy_cattle: t("Коровы", "Cows"),
  other_cattle: t("Быки и молодняк", "Bulls and young cattle"),
  sheep: t("Овцы и козы", "Sheep and goats"),
  horses: t("Лошади", "Horses"),
};
/** The animal a component counts, if it counts one. */
export const animalName = (subsector: string): string | undefined =>
  Object.entries(ANIMALS).find(([key]) => /^(enteric|manure)/.test(subsector) && subsector.endsWith(key))?.[1];

/** What the counted thing does. Empty when the row's name already says it. */
export function processName(subsector: string): string {
  if (subsector.startsWith("enteric")) return t("Пищеварение", "Digestion");
  if (subsector.startsWith("manure_on_soils")) return t("Навоз на полях", "Manure on fields");
  if (subsector.startsWith("manure")) return t("Хранение навоза", "Stored manure");
  return (
    (
      {
        cement_process: t("Известняк", "Limestone"),
        cement_fuel: t("Топливо печи", "Kiln fuel"),
        cement_electricity: t("Электричество", "Electricity"),
      } as Record<string, string>
    )[subsector] ?? ""
  );
}

/** What a factor is for: «на корову», “per cow” from t/head/yr. */
export function perUnit(subsector: string, unit: string): string {
  const per: Record<string, string> = {
    "t/TJ": t("ТДж", "TJ"),
    "t/mln_m3": t("млн м³", "million m³"),
    "t/MWh": t("МВт·ч", "MWh"),
  };
  const animal = subsector.endsWith("dairy_cattle")
    ? t("корову", "cow")
    : subsector.endsWith("sheep")
      ? t("овцу или козу", "sheep or goat")
      : subsector.endsWith("horses")
        ? t("лошадь", "horse")
        : t("голову", "animal");
  return `${t("на", "per")} ${per[unit] ?? animal}`;
}
const GASES: Record<string, string> = {
  CH4: "CH₄",
  CH4_fossil: "CH₄",
  CO2: "CO₂",
  N2O: "N₂O",
  CO2e: t("CO₂-экв.", "CO₂e"),
};
export const gasName = (gas: string) => GASES[gas] ?? gas;

/** How a regional total is shared between districts, by the API's `shared_by`. */
export function sharedBy(rule: string): string {
  if (rule.startsWith("livestock"))
    return t("по скоту на мясо, январь–сентябрь 2026", "by livestock for meat, January–September 2026");
  if (rule.startsWith("milk")) return t("по надоям, январь–сентябрь 2026", "by milk, January–September 2026");
  if (rule.startsWith("fruit")) return t("по площади садов", "by orchard area");
  if (rule.startsWith("sown")) return t("по площади посевов", "by crop area");
  if (rule.includes("without gas")) return t("по населению без газа", "by people without gas");
  if (rule.includes("with gas")) return t("по населению с газом", "by people with gas");
  return t("по населению", "by population");
}

export const plantName = (name: string) => name.replace(" (AMMC-built)", "");

/** Known gaps, by the API's subsector. Without a reason of its own, a gap means that nobody publishes figures for the region. */
export const GAPS: Record<string, [name: string, why?: string]> = {
  saxaul_and_shrubs: [t("Саксаул и кустарники", "Saxaul and shrubs"), t("Нет надёжной карты", "No reliable map")],
  soil_carbon: [t("Углерод в почве", "Soil carbon")],
  poultry_pigs_donkeys: [t("Птица, свиньи, ослы", "Poultry, pigs, donkeys")],
  rice_and_crop_residues: [t("Рис и остатки урожая", "Rice and crop residues")],
  cement_dal_teknik_zomin: [
    t("Завод Dal Teknik Zomin", "Dal Teknik Zomin plant"),
    t("Опрос заводов охватил только 2025 год", "The plant survey covers only 2025"),
  ],
  dump_sites: [
    t("Отдельные свалки", "Single dumps"),
    t(
      "Их метан учтён в бытовых отходах, доля каждой неизвестна",
      "Their methane is in household waste; the share of each is unknown",
    ),
  ],
  fluorinated_gases: [t("Фторсодержащие газы", "Fluorinated gases")],
  lime_glass_bricks: [t("Известь, стекло, кирпич", "Lime, glass, bricks")],
  coal: [t("Уголь", "Coal")],
  farm_machinery: [
    t("Сельхозтехника", "Farm machinery"),
    t(
      "Данные о топливе в кадастре ненадёжны: от 0,1 до 1,1 млн т в год",
      "Fuel data in the national inventory are unreliable: from 0.1 to 1.1 Mt a year",
    ),
  ],
  firewood_and_dung: [t("Дрова и кизяк", "Firewood and dung")],
  gas_transmission_leaks: [
    t("Утечки из магистральных газопроводов", "Leaks from gas transmission pipelines"),
    t("Прокачку по областям не публикуют", "Flows by region are not published"),
  ],
  industry_other_than_cement: [
    t("Промышленность, кроме цемента", "Industry other than cement"),
    t("Учтён только газ из сети", "Only gas from the network is counted"),
  ],
  rail_and_pipelines: [t("Железная дорога и трубопроводы", "Railways and pipelines")],
  industrial_landfill: [
    t("Промышленные отходы", "Industrial waste"),
    t("Почти все на рудниках за пределами области", "Almost all at mines outside the region"),
  ],
  industrial_wastewater: [t("Промышленные стоки", "Industrial wastewater")],
};
