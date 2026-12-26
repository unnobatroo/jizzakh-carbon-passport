/** What happened to the emissions, and what changed only in the data behind them. */
import type { Note, Plant } from "./api";
import { whole } from "./format";
import type { Cite } from "./sources";
import { plantName } from "./words";

/** `when` is what the evidence allows: a month, a season or a span of years. `year` is the one to open. */
export type Event = { kind: "opened" | "fuel" | "stopped" | "data"; year: number; when: string; title: string; text: string; cites: Cite[]; plant?: string };

const kilns = (what: string): Cite[] => [{ source: "kilns", place: "2015–2026", what }];

function eventOf(note: Note, plants: Plant[]): Event {
  const { kind, year, year_to, plant = "" } = note;
  const name = plant ? plantName(plant) : "";
  const when = year_to > year ? `${year}–${year_to}` : `${year}`;
  const about = { year, plant: plant ?? undefined };
  switch (kind) {
    case "kiln_opened":
      return { ...about, kind: "opened", when: `август ${year}`, title: `Открылся ${name}`, text: name.startsWith("Huaxin") ? "Печь видна на тепловых снимках со второй половины года." : "До 2021 года на этом месте была степь. Печь работает на угле.", cites: kilns("Запуск печи") };
    case "kiln_stopped":
      return { ...about, kind: "stopped", year: year - 1, when: "около июня 2024", title: `Остановилась печь ${name}`, text: "На тепловых снимках печь остыла. Завод продолжает молоть цемент.", cites: kilns("Остановка печи") };
    case "assumed_output": {
      const cement = plants.find((p) => p.name === plant)?.years.find((y) => y.year === year)?.cement_t ?? 0;
      return { ...about, kind: "data", when, title: `${name}: выпуск неизвестен`, text: `Для каждого года взято среднее за 2021–2023: ${whole(cement / 1000)} тыс. т цемента.`, cites: kilns("Выпуск цемента") };
    }
    case "estimated_output":
      if (name === "Jizzax sement") return { ...about, kind: "data", when, title: `${name}: выпуск оценён`, text: "По числу ночей, когда спутник видел горячую печь. Точность ±40%.", cites: kilns("Выпуск цемента") };
      return { ...about, kind: "data", when, title: `${name}: выпуск оценён`, text: "По производству цемента в стране.", cites: [{ source: "siat", place: "таблица 3902", what: "Производство цемента" }] };
    case "series_break":
      return note.subsectors.includes("cement_fuel")
        ? { ...about, kind: "fuel", when: "зима 2021–22", title: `${name}, вероятно, перешёл на уголь`, text: "На снимках рядом с заводом появилась куча угля. Раньше печь работала на газе.", cites: kilns("Топливо печи") }
        : { ...about, kind: "data", when, title: "Крупного скота стало на 17% меньше", text: "Вероятно, из-за сельхозпереписи, а не сокращения стада.", cites: [{ source: "siat", place: "таблица 2033", what: "Крупный рогатый скот" }] };
  }
}

/** The national inventory ends in 2022, so this holds for every district. */
const HELD: Event = { kind: "data", year: 2023, when: "2023–2025", title: "Нет новых данных по стране", text: "Транспорт, отходы и удобрения посчитаны по 2022 году.", cites: [{ source: "inventory", place: "1990–2022", what: "Итоги по стране" }] };

export const eventsOf = (notes: Note[], plants: Plant[]): Event[] =>
  [...notes.filter((n) => n.scopes.includes("scope_1")).map((n) => eventOf(n, plants)), HELD].sort((a, b) => a.year - b.year || Number(a.kind === "data") - Number(b.kind === "data"));
