/** Russian wording for the codes and English notes that the API stores. */
import type { Note, Plant } from "./api";
import { whole } from "./format";

const ANIMALS: Record<string, string> = { dairy_cattle: "Коровы", other_cattle: "Остальной крупный скот", sheep: "Овцы и козы", horses: "Лошади" };
const PROCESSES = { enteric: "пищеварение", manure_on_soils: "навоз на полях", manure: "хранение навоза" };

const NAMES: Record<string, string> = {
  natural_gas: "Природный газ",
  gas_distribution_leaks: "Утечки из газовых сетей",
  lpg: "Газ в баллонах",
  road: "Автомобили",
  fertiliser: "Азотные удобрения",
  household_landfill: "Бытовые свалки",
  household_wastewater: "Бытовые стоки",
  forest: "Арчовый лес",
  orchards: "Сады",
  annual_cropland: "Однолетние посевы",
  grid_electricity: "Электроэнергия из сети",
  cement_process: "CO₂ из известняка",
  cement_fuel: "Топливо для печи",
  cement_electricity: "Электроэнергия цементных заводов",
};
/** enteric_dairy_cattle becomes «Коровы: пищеварение». */
export function componentName(subsector: string): string {
  const [, process, animal] = subsector.match(/^(enteric|manure_on_soils|manure)_(.+)$/) ?? [];
  return process && animal ? `${ANIMALS[animal]}: ${PROCESSES[process as keyof typeof PROCESSES]}` : (NAMES[subsector] ?? subsector);
}

/** What is counted, in the case that follows a number. */
export function inputName(subsector: string, unit: string): string {
  if (unit === "head") return subsector.endsWith("dairy_cattle") ? "коров" : subsector.endsWith("sheep") ? "овец и коз" : subsector.endsWith("horses") ? "лошадей" : "голов скота";
  const names: Record<string, string> = { TJ: "ТДж тепла", mln_m3: "млн м³ газа", MWh: "МВт·ч", ha: subsector === "forest" ? "га леса" : "га садов", people: "жителей", "private cars": "машин", "t N": "т азота", "t cement": "т цемента" };
  return names[unit] ?? unit;
}

/** «61 кг CH₄ на корову» from 0.061 t/head/yr. */
export function factorUnit(subsector: string, unit: string, gas: string): string {
  const per: Record<string, string> = { "t/TJ": "ТДж", "t/mln_m3": "млн м³", "t/MWh": "МВт·ч" };
  const animal = subsector.endsWith("dairy_cattle") ? "корову" : subsector.endsWith("sheep") ? "овцу или козу" : subsector.endsWith("horses") ? "лошадь" : "голову";
  return `${gasName(gas)} на ${per[unit] ?? animal}`;
}
const GASES: Record<string, string> = { CH4: "CH₄", CH4_fossil: "CH₄", CO2: "CO₂", N2O: "N₂O", CO2e: "CO₂-экв." };
export const gasName = (gas: string) => GASES[gas] ?? gas;

/** For figures that one multiplication does not give. */
export function stepsOf(subsector: string, year: number): string {
  if (subsector.startsWith("cement")) return year === 2025 ? "Завод сам сообщил эту цифру в опросе." : "Выпуск цемента × показатели завода из опроса 2025 года.";
  if (subsector.startsWith("manure_on_soils")) return "Азот в навозе за год × доля, которая уходит в воздух как N₂O.";
  const steps: Record<string, string> = {
    orchards: "Каждая посадка считается по возрасту: 2,1 т углерода с гектара в год, пока не накопится 63 т. Углерод × 44/12 = CO₂.",
    forest: "0,146 т углерода с гектара в год минус потери леса. Углерод × 44/12 = CO₂.",
    road: "Выбросы транспорта всей страны × доля области в легковых машинах.",
    household_landfill: "Выбросы свалок страны на одного жителя × число жителей.",
    household_wastewater: "Выбросы стоков страны на одного жителя × число жителей.",
    fertiliser: "Азот удобрений по стране × доля области в орошаемых посевах × доля, которая уходит в воздух как N₂O.",
  };
  return steps[subsector] ?? "";
}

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
