import { Lightbulb, MapPin } from "lucide-react";
import { useState } from "react";
import type { Area, GridFactor, Plant } from "./api";
import { Axis, lines, marksTo } from "./Axis";
import { Named } from "./Cite";
import { LOCALE, mass, number, percent } from "./format";
import { Heading } from "./Heading";
import { PARTS } from "./parts";
import { type Cite, gridCites, inInventory, plantTable, sentinelImage, surveyGrid } from "./sources";
import { t } from "./lang";

/** The files of etl/site_pictures.py, a clear day a year, and what they show. */
const PICTURES: [day: string, when: string, what: string][] = [
  ["2019-10-12", t("Октябрь 2019", "October 2019"), t("голая степь", "bare steppe")],
  ["2021-08-22", t("Август 2021", "August 2021"), t("площадка под завод", "ground cleared for the plant")],
  ["2022-07-23", t("Июль 2022", "July 2022"), t("идёт стройка", "under construction")],
  ["2023-08-02", t("Август 2023", "August 2023"), t("идёт стройка", "under construction")],
  ["2024-08-31", t("Август 2024", "August 2024"), t("завод заработал", "the plant opens")],
  ["2025-06-27", t("Июнь 2025", "June 2025"), t("завод работает", "the plant is running")],
  ["2026-09-15", t("Сентябрь 2026", "September 2026"), t("завод работает", "the plant is running")],
];
const FORISH_PLANT = "Jizzax sement";

/** Carbon in the juniper forest, t/ha: the inventory's juniper row against its own 29 m³/ha of wood. */
const FOREST: [name: string, stock: number][] = [
  [t("было", "before"), 71.4],
  [t("стало", "now"), 20.7],
];
const FOREST_CITES: Cite[] = [
  inInventory("6.10", t("Биомасса можжевельника", "Juniper biomass")),
  inInventory("6.3.1", t("Запас древесины, 29 м³/га", "Wood stock, 29 m³/ha")),
];
const plantCites = (plant: Plant): Cite[] => [
  sentinelImage(t("Снимок площадки", "Image of the site"), PICTURES.at(-1)![1], PICTURES.at(-1)![0], plant),
  plantTable(t("Выбросы за 2025 год, оценка опроса", "Emissions in 2025, survey estimate")),
];
const GRID_CITES: Cite[] = [surveyGrid(t("2015–2023 годы", "2015–2023")), ...gridCites(2024, 2025)];

type Props = {
  region: Area;
  plants: Plant[];
  grid: GridFactor[];
  year: number;
  pinned: string;
  onPin: (plant: string, year: number) => void;
};

/** What the latest check changed in the picture of the region. */
export function Findings({ region, plants, grid, year, pinned, onPin }: Props) {
  const plant = plants.find((p) => p.name.startsWith(FORISH_PLANT))!;
  const emitted = plant.years.at(-1)!;
  const total = region.years.find((y) => y.year === emitted.year)!.gross_scope1_tco2e.value!;
  const last = grid.at(-1)!;
  const before = grid.find((g) => g.year === 2023)!;
  const marks = marksTo(1000 * Math.max(...grid.map((g) => g.t_per_mwh)));
  const top = marks.at(-1)! / 1000;
  return (
    <section id="findings">
      <Heading icon={Lightbulb} title={t("Главные выводы", "Main findings")} />
      <Film />
      <div className="finding">
        <h3>
          <Named name={t("Новый цементный завод в Фарише", "A new cement plant in Forish")} cites={plantCites(plant)} />
        </h3>
        <button
          type="button"
          className="pin"
          aria-pressed={pinned === plant.name && year === emitted.year}
          onClick={() => onPin(plant.name, emitted.year)}
        >
          <MapPin size={16} aria-hidden /> {t("На карте", "On the map")}
        </button>
        <p>
          {t(
            <>
              Jizzax sement работает с августа 2024 года. За {emitted.year} год он выбросил около{" "}
              {mass(emitted.scope1_tco2e)}, это {percent(emitted.scope1_tco2e / total)} выбросов области.
            </>,
            <>
              Jizzax sement has been running since August 2024. In {emitted.year} it emitted about{" "}
              {mass(emitted.scope1_tco2e)}, or {percent(emitted.scope1_tco2e / total)} of the region’s emissions.
            </>,
          )}
        </p>
      </div>
      <div className="findings">
        <div>
          <h3>
            <Named name={t("Электричество стало чище", "Electricity got cleaner")} cites={GRID_CITES} />
          </h3>
          <div className="plot">
            <small>{t("г CO₂ на кВт·ч", "g CO₂ per kWh")}</small>
            <Axis marks={marks} />
            <div
              className="grid lined"
              style={lines(marks)}
              role="img"
              aria-label={`${t("CO₂ в сети, кг на кВт·ч", "Grid CO₂, kg per kWh")}: ${grid.map((g) => `${g.year}: ${g.t_per_mwh.toLocaleString(LOCALE)}`).join(", ")}`}
            >
              {grid.map(({ year, t_per_mwh }) => (
                <span key={year} title={`${year}: ${Math.round(1000 * t_per_mwh)} ${t("г", "g")}`}>
                  {(year === before.year || year === last.year) && <b>{Math.round(1000 * t_per_mwh)}</b>}
                  <i
                    style={{ height: `${(100 * t_per_mwh) / top}%`, background: PARTS.grid_electricity!.colour }}
                    data-quiet={year <= before.year || undefined}
                  />
                  {(year === grid[0]!.year || year === before.year || year === last.year) && <small>{year}</small>}
                </span>
              ))}
            </div>
          </div>
          <p>
            {t(
              <>
                За два года на {percent(1 - last.t_per_mwh / before.t_per_mwh)} меньше: заработали солнечные и ветровые
                станции.
              </>,
              <>
                Down {percent(1 - last.t_per_mwh / before.t_per_mwh)} in two years, as solar and wind farms started up.
              </>,
            )}
          </p>
        </div>
        <div>
          <h3>
            <Named
              name={t("Углерода в лесах втрое меньше", "Forests hold a third of the carbon we thought")}
              cites={FOREST_CITES}
            />
          </h3>
          <dl className="stock">
            {FOREST.map(([name, stock], i) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>
                  <i
                    style={{
                      width: `${(100 * stock) / FOREST[0]![1]}%`,
                      background: PARTS.forest!.colour,
                      opacity: i ? 1 : 0.4,
                    }}
                  />
                  <b>
                    {number(stock)}&nbsp;{t("т/га", "t/ha")}
                  </b>
                </dd>
              </div>
            ))}
          </dl>
          <p>
            {t(
              "Тонн углерода на гектар арчи. По двум спутниковым картам от 19 до 30. Годовое поглощение от этого не меняется.",
              "Tonnes of carbon per hectare of juniper. Two satellite maps give 19 to 30. The yearly uptake does not change.",
            )}
          </p>
        </div>
      </div>
    </section>
  );
}

/** One place, seven years. A small picture opens the large one. */
function Film() {
  const [shown, setShown] = useState(PICTURES.length - 1);
  const [, when, what] = PICTURES[shown]!;
  return (
    <figure className="film">
      <div>
        {PICTURES.map(([day], i) => (
          <img
            key={day}
            src={`${import.meta.env.BASE_URL}forish/${day}.webp`}
            alt=""
            width={840}
            height={840}
            loading="lazy"
            data-shown={i === shown || undefined}
          />
        ))}
        <figcaption aria-live="polite">
          <b>{when}</b> {what}
        </figcaption>
      </div>
      <fieldset>
        <legend className="sr-only">
          {t("Снимок площадки завода в Фарише, год", "Image of the plant site in Forish, year")}
        </legend>
        {PICTURES.map(([day], i) => (
          <label key={day}>
            <input type="radio" name="picture" checked={i === shown} onChange={() => setShown(i)} />
            <img src={`${import.meta.env.BASE_URL}forish/${day}.webp`} alt="" width={840} height={840} loading="lazy" />
            <small>{day.slice(0, 4)}</small>
          </label>
        ))}
      </fieldset>
    </figure>
  );
}
