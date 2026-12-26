/** Russian wording for the codes and English notes that the API stores. */
import type { Note, Plant } from "./api";
import { whole } from "./format";
import names from "./names.json";

/** The workbook uses the same names. */
export const componentName = (subsector: string): string => names.components[subsector as keyof typeof names.components] ?? subsector;
export const stepName = (step: string): string => names.steps[step as keyof typeof names.steps] ?? step;
export const unitName = (unit: string): string => names.units[unit as keyof typeof names.units] ?? unit;

const ANIMALS: Record<string, string> = { dairy_cattle: "Коровы", other_cattle: "Остальной крупный скот", sheep: "Овцы и козы", horses: "Лошади" };
/** The animal a component counts, if it counts one. */
export const animalName = (subsector: string): string | undefined => Object.entries(ANIMALS).find(([key]) => /^(enteric|manure)/.test(subsector) && subsector.endsWith(key))?.[1];

/** What the counted thing does. Empty when the row's name already says it. */
export function processName(subsector: string): string {
  if (subsector.startsWith("enteric")) return "Пищеварение";
  if (subsector.startsWith("manure_on_soils")) return "Навоз на полях";
  if (subsector.startsWith("manure")) return "Навоз в хранилищах";
  return ({ cement_process: "Известняк", cement_fuel: "Топливо печи", cement_electricity: "Электроэнергия" } as Record<string, string>)[subsector] ?? "";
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
  if (rule.startsWith("livestock")) return "по скоту, сданному на мясо в районах за январь–сентябрь 2026 года";
  if (rule.startsWith("milk")) return "по надоям молока в районах за январь–сентябрь 2026 года";
  if (rule.startsWith("fruit")) return "по площади садов в районах";
  if (rule.startsWith("sown")) return "по площади посевов в районах";
  if (rule.includes("without gas")) return "по числу жителей в домах без газа";
  if (rule.includes("with gas")) return "по числу жителей в домах с газом";
  return "по числу жителей";
}

export const plantName = (name: string) => (name.startsWith("Huaxin") ? "Huaxin Cement Jizzakh" : "Jizzakh Cement Plant");

export type Event = { year: number; when: string; text: string; isReal: boolean };
/** `isReal` parts what happened on the ground from what changed only in the records. */
export function eventOf(note: Note, plants: Plant[]): Event {
  const plant = note.plant ? plantName(note.plant) : "";
  const event = (isReal: boolean, text: string, year = note.year): Event => ({ year, when: note.year_to > note.year ? `${note.year}–${note.year_to}` : `${year}`, text, isReal });
  switch (note.kind) {
    case "kiln_opened":
      return event(true, `Открылся цементный завод ${plant}.`);
    case "kiln_stopped":
      return event(true, `Печь ${plant} остановилась примерно в июне. С тех пор завод только мелет цемент.`, note.year - 1);
    case "assumed_output": {
      const cement = plants.find((p) => p.name === note.plant)?.years.find((y) => y.year === note.year)?.cement_t ?? 0;
      return event(false, `Выпуск ${plant} неизвестен. Взято одинаковое среднее, ${whole(cement / 1000)} тыс. т цемента в год.`);
    }
    case "estimated_output":
      return event(false, `Выпуск ${plant} оценён по производству цемента в стране.`);
    case "series_break":
      return note.subsectors.includes("cement_fuel")
        ? event(true, `${plant} перешёл с газа на уголь. Это видно на спутниковых снимках.`)
        : event(false, "Крупного скота в статистике области стало на 17% меньше. Скорее всего, это итог переписи, а не настоящее сокращение.");
  }
}

/** Known gaps, by the API's subsector. */
export const GAPS: Record<string, [name: string, why: string]> = {
  saxaul_and_shrubs: ["Саксаул и кустарники", "Известно, как они растут, но нет надёжной карты, где."],
  soil_carbon: ["Углерод в почве", "Почвы области не измеряли."],
  poultry_pigs_donkeys: ["Птица, свиньи и ослы", "Поголовье по области не публикуют."],
  rice_and_crop_residues: ["Рис и остатки урожая", "Нет данных по области. В стране остатки дают 0,2% выбросов N₂O от почв."],
  cement_dal_teknik_zomin: ["Цементный завод Dal Teknik Zomin", "В опросе 2025 года у него 11,8 тыс. т CO₂, но нет координат."],
  cement_jizzakh_cement_mcj: ["Запись Jizzakh Cement MCJ", "В опросе у неё 496,9 тыс. т CO₂, но адреса нет нигде, а на снимках не видно второй большой печи. Возможно, это дубль."],
  fluorinated_gases: ["Фторсодержащие газы", "Нет данных по области."],
  lime_glass_bricks: ["Известь, стекло и кирпич", "Нет списка заводов с объёмом выпуска."],
  coal: ["Уголь", "Нет данных по области, а национальный кадастр не раскрывает разбивку топлива."],
  farm_machinery: ["Сельхозтехника", "Топливо в кадастре скачет с 0,1 до 1,1 млн т, поэтому брать от него долю нельзя."],
  firewood_and_dung: ["Дрова и кизяк", "Нет данных по области."],
  gas_transmission_leaks: ["Утечки из магистральных газопроводов", "Прокачку по областям не публикуют."],
  industry_other_than_cement: ["Промышленность, кроме цемента", "Учтён только газ из сети. Другое топливо по областям не публикуют."],
  rail_and_pipelines: ["Железная дорога и трубопроводы", "Нет данных по области."],
  industrial_landfill: ["Промышленные отходы", "Почти все они на рудниках за пределами области."],
  industrial_wastewater: ["Промышленные стоки", "Нет данных по области."],
};

export const METHOD: [title: string, text: string][] = [
  ["Статистика области", "Газ, электричество, скот и посевы взяты из данных Национального комитета статистики."],
  ["Доля от страны", "Транспорт, свалки, стоки и удобрения взяты из национального кадастра и пересчитаны на область. Кадастр кончается 2022 годом, для 2023–2025 взяты показатели 2022 года."],
  ["Цемент", "За 2025 год есть опрос заводов. Более ранние годы восстановлены по спутниковым снимкам и производству цемента в стране."],
  ["Районы", "Почти всё, кроме цемента, — это доля от цифры области. Своих данных у районов пока нет."],
  ["Сады", "Прирост взят из руководства МГЭИК 2006 года, как в национальном кадастре. По значениям 2019 года деревья области поглотили бы за 2025 год 28 тыс. т, а не 102."],
  ["Диапазон", "Настоящее значение, вероятно, лежит в этих пределах (95%). Часть диапазонов оценили составители."],
];
