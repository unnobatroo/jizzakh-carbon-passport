/** What happened to the emissions, and what changed only in the data behind them. */
import type { Note, Plant } from "./api";
import { whole } from "./format";
import { type Cite, inInventory, kilnYears, siatTable } from "./sources";
import { plantName } from "./words";
import { t } from "./lang";

/** `when` is what the evidence allows: a month, a season or a span of years. `year` is the one to open, `month` only orders two events of one year. */
export type Event = {
  kind: "opened" | "fuel" | "stopped" | "data";
  year: number;
  month?: number;
  when: string;
  title: string;
  text: string;
  cites: Cite[];
  plant?: string;
};

function eventOf(note: Note, plants: Plant[]): Event {
  const { kind, year, year_to, plant = "" } = note;
  const name = plant ? plantName(plant) : "";
  const when = year_to > year ? `${year}–${year_to}` : `${year}`;
  const about = { year, plant: plant ?? undefined };
  switch (kind) {
    case "kiln_opened":
      return {
        ...about,
        kind: "opened",
        month: 8,
        when: t(`август ${year}`, `August ${year}`),
        title: t(`Открылся ${name}`, `${name} opened`),
        text: name.startsWith("Huaxin")
          ? t(
              "Печь видна на тепловых снимках со второй половины года.",
              "The kiln shows on thermal images from the second half of the year.",
            )
          : t(
              "До 2021 года на этом месте была степь. Печь работает на угле.",
              "Until 2021 this was open steppe. The kiln burns coal.",
            ),
        cites: [kilnYears(t("Запуск печи", "Start of the kiln"))],
      };
    case "kiln_stopped":
      return {
        ...about,
        kind: "stopped",
        year: year - 1,
        month: 6,
        when: t("около июня 2024", "about June 2024"),
        title: t(`Остановилась печь ${name}`, `Kiln of ${name} stopped`),
        text: t(
          "На тепловых снимках печь остыла. Завод продолжает молоть цемент.",
          "Thermal images show the kiln has cooled. The plant still grinds cement.",
        ),
        cites: [kilnYears(t("Остановка печи", "Stop of the kiln"))],
      };
    case "assumed_output": {
      const cement = plants.find((p) => p.name === plant)?.years.find((y) => y.year === year)?.cement_t ?? 0;
      return {
        ...about,
        kind: "data",
        when,
        title: t(`${name}: выпуск неизвестен`, `${name}: output unknown`),
        text: t(
          `Для каждого года взято среднее за 2021–2023: ${whole(cement / 1000)} тыс. т цемента.`,
          `Every year uses the 2021–2023 average: ${whole(cement / 1000)} kt of cement.`,
        ),
        cites: [kilnYears(t("Выпуск цемента", "Cement output"))],
      };
    }
    case "estimated_output":
      if (name === "Jizzax sement")
        return {
          ...about,
          kind: "data",
          when,
          title: t(`${name}: выпуск оценён`, `${name}: output estimated`),
          text: t(
            "По числу ночей, когда спутник видел горячую печь. Возможная ошибка от −40% до +70%.",
            "From the number of nights a satellite saw the kiln hot. It may be off by −40% to +70%.",
          ),
          cites: [kilnYears(t("Выпуск цемента", "Cement output"))],
        };
      return {
        ...about,
        kind: "data",
        when,
        title: t(`${name}: выпуск оценён`, `${name}: output estimated`),
        text: t("По производству цемента в стране.", "From the country’s cement output."),
        cites: [siatTable(3902)],
      };
    case "series_break":
      return note.subsectors.includes("cement_fuel")
        ? {
            ...about,
            kind: "fuel",
            when: t("зима 2021–22", "winter 2021–22"),
            title: t(`${name}, вероятно, перешёл на уголь`, `${name} probably switched to coal`),
            text: t(
              "На снимках рядом с заводом появилась куча угля. Раньше печь работала на газе.",
              "Images show a new coal pile beside the plant. The kiln burned gas before.",
            ),
            cites: [kilnYears(t("Топливо печи", "Kiln fuel"))],
          }
        : {
            ...about,
            kind: "data",
            when,
            title: t("Крупного скота стало на 17% меньше", "17% fewer cattle"),
            text: t(
              "Вероятно, из-за сельхозпереписи, а не сокращения стада.",
              "Probably due to the farm census, not a smaller herd.",
            ),
            cites: [siatTable(2033)],
          };
  }
}

/** The national inventory ends in 2022, so this holds for every district. */
const HELD: Event = {
  kind: "data",
  year: 2023,
  when: "2023–2025",
  title: t("Нет новых данных по стране", "No newer national data"),
  text: t(
    "Транспорт, отходы и удобрения посчитаны по 2022 году.",
    "Transport, waste and fertiliser are based on 2022.",
  ),
  cites: [
    inInventory("3.23", t("Транспорт", "Transport")),
    inInventory("7.4", t("Свалки", "Landfills")),
    inInventory("7.16", t("Стоки", "Wastewater")),
    inInventory("5.24", t("Удобрения", "Fertiliser")),
  ],
};

export const eventsOf = (notes: Note[], plants: Plant[]): Event[] =>
  [...notes.filter((n) => n.scopes.includes("scope_1")).map((n) => eventOf(n, plants)), HELD].sort(
    (a, b) =>
      a.year - b.year || Number(a.kind === "data") - Number(b.kind === "data") || (a.month ?? 0) - (b.month ?? 0),
  );
