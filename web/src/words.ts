/** Russian wording for the codes and English notes that the API stores. */
import names from "./names.json";

/** The workbook uses the same names. */
export const componentName = (subsector: string): string => names.components[subsector as keyof typeof names.components] ?? subsector;
export const stepName = (step: string): string => names.steps[step as keyof typeof names.steps] ?? step;
export const unitName = (unit: string): string => names.units[unit as keyof typeof names.units] ?? unit;

const ANIMALS: Record<string, string> = { dairy_cattle: "Коровы", other_cattle: "Быки и молодняк", sheep: "Овцы и козы", horses: "Лошади" };
/** The animal a component counts, if it counts one. */
export const animalName = (subsector: string): string | undefined => Object.entries(ANIMALS).find(([key]) => /^(enteric|manure)/.test(subsector) && subsector.endsWith(key))?.[1];

/** What the counted thing does. Empty when the row's name already says it. */
export function processName(subsector: string): string {
  if (subsector.startsWith("enteric")) return "Пищеварение";
  if (subsector.startsWith("manure_on_soils")) return "Навоз на полях";
  if (subsector.startsWith("manure")) return "Хранение навоза";
  return ({ cement_process: "Известняк", cement_fuel: "Топливо печи", cement_electricity: "Электричество" } as Record<string, string>)[subsector] ?? "";
}

/** What a factor is for: «на корову» from t/head/yr. */
export function perUnit(subsector: string, unit: string): string {
  const per: Record<string, string> = { "t/TJ": "ТДж", "t/mln_m3": "млн м³", "t/MWh": "МВт·ч" };
  const animal = subsector.endsWith("dairy_cattle") ? "корову" : subsector.endsWith("sheep") ? "овцу или козу" : subsector.endsWith("horses") ? "лошадь" : "голову";
  return `на ${per[unit] ?? animal}`;
}
const GASES: Record<string, string> = { CH4: "CH₄", CH4_fossil: "CH₄", CO2: "CO₂", N2O: "N₂O", CO2e: "CO₂-экв." };
export const gasName = (gas: string) => GASES[gas] ?? gas;

/** How a regional total is shared between districts, by the API's `shared_by`. */
export function sharedBy(rule: string): string {
  if (rule.startsWith("livestock")) return "по скоту на мясо, январь–сентябрь 2026";
  if (rule.startsWith("milk")) return "по надоям, январь–сентябрь 2026";
  if (rule.startsWith("fruit")) return "по площади садов";
  if (rule.startsWith("sown")) return "по площади посевов";
  if (rule.includes("without gas")) return "по населению без газа";
  if (rule.includes("with gas")) return "по населению с газом";
  return "по населению";
}

export const plantName = (name: string) => (name.startsWith("Huaxin") ? "Huaxin Cement Jizzakh" : "Jizzakh Cement Plant");

/** Known gaps, by the API's subsector. Without a reason of its own, a gap means that nobody publishes figures for the region. */
export const GAPS: Record<string, [name: string, why?: string]> = {
  saxaul_and_shrubs: ["Саксаул и кустарники", "Нет надёжной карты"],
  soil_carbon: ["Углерод в почве"],
  poultry_pigs_donkeys: ["Птица, свиньи, ослы"],
  rice_and_crop_residues: ["Рис и остатки урожая"],
  cement_dal_teknik_zomin: ["Завод Dal Teknik Zomin", "11,8 тыс. т CO₂ по опросу, но нет координат"],
  cement_jizzakh_cement_mcj: ["Запись Jizzakh Cement MCJ", "496,9 тыс. т CO₂ по опросу, но нет адреса, а на снимках не видно второй большой печи. Возможно, дубль"],
  fluorinated_gases: ["Фторсодержащие газы"],
  lime_glass_bricks: ["Известь, стекло, кирпич"],
  coal: ["Уголь"],
  farm_machinery: ["Сельхозтехника", "Данные о топливе в кадастре ненадёжны: от 0,1 до 1,1 млн т в год"],
  firewood_and_dung: ["Дрова и кизяк"],
  gas_transmission_leaks: ["Утечки из магистральных газопроводов", "Прокачку по областям не публикуют"],
  industry_other_than_cement: ["Промышленность, кроме цемента", "Учтён только газ из сети"],
  rail_and_pipelines: ["Железная дорога и трубопроводы"],
  industrial_landfill: ["Промышленные отходы", "Почти все на рудниках за пределами области"],
  industrial_wastewater: ["Промышленные стоки"],
};

export const METHOD: [title: string, text: string][] = [
  ["Газ, электричество, скот, посевы", "Областные таблицы Национального комитета статистики."],
  ["Транспорт, отходы, удобрения", "Доля области в итоге национального кадастра. Он заканчивается 2022 годом, поэтому для 2023–2025 взяты показатели 2022 года."],
  ["Цемент", "2025 год: опрос заводов. Раньше: спутниковые снимки и производство цемента в стране."],
  ["CO₂-экв.", "ПГП за 100 лет из Пятого доклада МГЭИК: CH₄\u00a028, N₂O\u00a0265."],
  ["Районы", "Доля от итога области, кроме цемента и леса."],
  ["Сады", "Прирост по руководству МГЭИК 2006 года, как в кадастре. По значениям 2019 года поглощение области в 2025 году было бы 28 тыс. т, а не 102."],
  ["Посевы", "Поглощение принято за ноль: после уборки углерод возвращается в воздух."],
  ["Диапазон", "95%. Часть диапазонов — оценка составителей."],
];
