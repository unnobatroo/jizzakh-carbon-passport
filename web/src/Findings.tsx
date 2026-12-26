import { Lightbulb, MapPin } from "lucide-react";
import { useState } from "react";
import type { Area, GridFactor, Plant } from "./api";
import { Named } from "./Cite";
import { mass, number, percent } from "./format";
import { Heading } from "./Heading";
import { PARTS } from "./parts";
import type { Cite } from "./sources";

/** The files of etl/site_pictures.py, a clear day a year, and what they show. */
const PICTURES: [day: string, when: string, what: string][] = [
  ["2019-10-12", "Октябрь 2019", "голая степь"],
  ["2021-08-22", "Август 2021", "площадка под завод"],
  ["2022-07-23", "Июль 2022", "идёт стройка"],
  ["2023-08-02", "Август 2023", "идёт стройка"],
  ["2024-08-31", "Август 2024", "завод заработал"],
  ["2025-06-27", "Июнь 2025", "завод работает"],
  ["2026-09-15", "Сентябрь 2026", "завод работает"],
];
const FORISH_PLANT = "Jizzax sement";

/** Carbon in the juniper forest, t/ha: the inventory's juniper row against its own 29 m³/ha of wood. */
const FOREST = [["было", 71.4], ["стало", 20.7]] as const;
const FOREST_CITES: Cite[] = [{ source: "inventory", place: "табл. 6.10 и с. 182", what: "Запас углерода и запас древесины, 29 м³/га" }];
const PLANT_CITES: Cite[] = [{ source: "kilns", place: "2019–2026", what: "Снимки площадки" }, { source: "cement", place: "табл. 4.2", what: "Выбросы за 2025 год, оценка опроса" }];
const GRID_CITES: Cite[] = [{ source: "grid", place: "2021–2025", what: "CO₂ электростанций и выработка" }];

type Props = { region: Area; plants: Plant[]; grid: GridFactor[]; pinned: string; onPin: (plant: string, year: number) => void };

/** What the latest check changed in the picture of the region. */
export function Findings({ region, plants, grid, pinned, onPin }: Props) {
  const plant = plants.find((p) => p.name.startsWith(FORISH_PLANT))!;
  const emitted = plant.years.at(-1)!;
  const total = region.years.find((y) => y.year === emitted.year)!.gross_scope1_tco2e.value!;
  const last = grid.at(-1)!;
  const before = grid.find((g) => g.year === 2023)!;
  const top = Math.max(...grid.map((g) => g.t_per_mwh));
  return (
    <section id="findings">
      <Heading icon={Lightbulb} title="Главные выводы" />
      <Film />
      <div className="finding">
        <h3><Named name="Новый цементный завод в Фарише" cites={PLANT_CITES} /></h3>
        <button type="button" className="pin" aria-pressed={pinned === plant.name} onClick={() => onPin(plant.name, emitted.year)}><MapPin size={16} aria-hidden /> На карте</button>
        <p>Jizzax sement работает с августа 2024 года. За {emitted.year} год он выбросил около {mass(emitted.scope1_tco2e)}, это {percent(emitted.scope1_tco2e / total)} выбросов области.</p>
      </div>
      <div className="findings">
        <div>
          <h3><Named name="Электричество стало чище" cites={GRID_CITES} /></h3>
          <div className="grid" role="img" aria-label={`CO₂ в сети, кг на кВт·ч: ${grid.map((g) => `${g.year}: ${g.t_per_mwh.toLocaleString("ru-RU")}`).join(", ")}`}>
            {grid.map(({ year, t_per_mwh }) => (
              <span key={year} title={`${year}: ${Math.round(1000 * t_per_mwh)} г`}>
                {(year === before.year || year === last.year) && <b>{Math.round(1000 * t_per_mwh)}</b>}
                <i style={{ height: `${(100 * t_per_mwh) / top}%`, background: PARTS.grid_electricity!.colour, opacity: year > before.year ? 1 : 0.4 }} />
                {(year === grid[0]!.year || year === before.year || year === last.year) && <small>{year}</small>}
              </span>
            ))}
          </div>
          <p>Граммов CO₂ на кВт·ч. За два года на {percent(1 - last.t_per_mwh / before.t_per_mwh)} меньше: заработали солнечные и ветровые станции.</p>
        </div>
        <div>
          <h3><Named name="Углерода в лесах втрое меньше" cites={FOREST_CITES} /></h3>
          <dl className="stock">{FOREST.map(([name, stock], i) => <div key={name}><dt>{name}</dt><dd><i style={{ width: `${(100 * stock) / FOREST[0][1]}%`, background: PARTS.forest!.colour, opacity: i ? 1 : 0.4 }} /><b>{number(stock)}</b></dd></div>)}</dl>
          <p>Тонн углерода на гектар арчи. По двум спутниковым картам от 19 до 30. Годовое поглощение от этого не меняется.</p>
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
        {PICTURES.map(([day], i) => <img key={day} src={`${import.meta.env.BASE_URL}forish/${day}.webp`} alt="" width={840} height={840} loading="lazy" data-shown={i === shown || undefined} />)}
        <figcaption aria-live="polite"><b>{when}</b> {what}</figcaption>
      </div>
      <fieldset>
        <legend className="sr-only">Снимок площадки завода в Фарише, год</legend>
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
