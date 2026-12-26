import { BookOpen, ChartColumn, ChevronDown, Download, FileSpreadsheet, Gauge, type LucideIcon, MapPin, Scale, TreePine, User, Zap } from "lucide-react";
import type { Dispatch, ReactNode, SetStateAction } from "react";
import { Advice } from "./Advice";
import { type Area, type AreaYear, type GridFactor, type Passport, type Plant, REGION, type Slice } from "./api";
import { Compare, ranked } from "./Compare";
import { areaName, change, mass, number, people, percent, range, whole } from "./format";
import { Findings } from "./Findings";
import { Heading } from "./Heading";
import { EMITTED } from "./metrics";
import { biggestFirst, type Metric, PARTS } from "./parts";
import { Mix, PartList } from "./PartList";
import { Sources } from "./Sources";
import { Tortoise } from "./Tortoise";
import { Timeline } from "./Timeline";
import { usePassport } from "./usePassport";
import { GAPS } from "./words";
import { YearColumns } from "./YearColumns";

type Props = {
  areas: Area[]; area: Area; plants: Plant[]; grid: GridFactor[]; metric: Metric; year: number; pinned: string;
  onArea: (code: string) => void; onYear: (year: number) => void; onPin: (plant: string, year: number) => void; onLayer: Dispatch<SetStateAction<string>>;
};

/** One passport, a subject to a section: the total, how it changed, where, and how far to trust it. */
export function Story({ areas, area, plants, grid, metric, year, pinned, onArea, onYear, onPin, onLayer }: Props) {
  const { passport, failed, isOld, retry } = usePassport(area.unit.code, year);
  const now = area.years.find((y) => y.year === year)!;
  const region = areas.find((a) => a.unit.code === REGION)!.years.find((y) => y.year === year)!;
  const isRegion = area.unit.code === REGION;
  const [emitted, electricity, land, net] = [now.gross_scope1_tco2e.value ?? 0, now.gross_scope2_tco2e.value ?? 0, now.lulucf_net_flux_tco2e.value ?? 0, now.net_territorial_tco2e.value ?? 0];
  const parts = biggestFirst(now, "scope_1");
  const components = passport?.components ?? [];
  const removed = Math.max(0, -land);
  const isKnown = now.tco2e_per_capita && now.tco2e_per_km2;

  return (
    <div className="story" aria-busy={isOld}>
      <section id="total">
        <p className="where"><MapPin size={16} aria-hidden /> {areaName(area.unit)}, {year} год {isKnown && <small>{people(emitted / now.tco2e_per_capita!)}, {whole(emitted / now.tco2e_per_km2!)} км²</small>}</p>
        <div className="answer">
          <h1>{mass(emitted)} <small>CO₂-экв.</small></h1>
          <p>Прямые выбросы<br /><small>диапазон {range(now.gross_scope1_tco2e)}</small></p>
        </div>
        <Mix parts={parts} />
        {failed && <p role="alert">Расчёты не загрузились. <button type="button" onClick={retry}>Повторить</button></p>}
        <PartList parts={parts} components={components} year={year} onToggle={(part, isOpen) => onLayer((was) => (isOpen ? part : was === part ? "total" : was))} />
        <dl className="facts">
          <Fact icon={User} name="На жителя" value={`${number(now.tco2e_per_capita ?? 0)} т`} note={isRegion ? "" : `в области ${number(region.tco2e_per_capita ?? 0)} т`} onShow={() => onLayer("person")} />
          <Fact icon={TreePine} name="Поглощение" value={mass(land)} note={`${percent(removed / emitted)} выбросов`} onShow={() => onLayer("trees")} />
          <Fact icon={Scale} name="Чистый баланс" value={mass(net)} note="" />
          <Fact icon={Zap} name="Электричество" value={mass(electricity)} note="не входит в сумму" onShow={() => onLayer("electricity")} />
        </dl>
      </section>

      {isRegion && <Findings region={area} {...{ plants, grid, pinned, onPin }} />}
      <Change area={area} year={year} onYear={onYear} />
      <Timeline {...{ area, plants, pinned, onPin }} />

      <section id="districts">
        <Heading icon={metric.icon} title={`${metric.title} по районам`}>{!isRegion && place(areas, area, metric, year)}</Heading>
        <Compare areas={areas} metric={metric} year={year} selected={area.unit.code} onSelect={onArea} />
      </section>

      <section id="trees">
        <Heading icon={TreePine} title="Поглощение">{mass(land)}</Heading>
        <div className="balance" role="img" aria-label={`Выбросы ${mass(emitted)}, поглощение ${mass(removed)}`}>
          <span>Выбросы</span><i style={{ width: "100%", background: EMITTED }} />
          <span>Поглощение</span><i style={{ width: `${(100 * removed) / emitted}%`, background: PARTS.orchards!.colour }} />
        </div>
        <p>Чистый баланс: <b>{mass(net)}</b>, диапазон {range(now.net_territorial_tco2e)}.</p>
        <PartList parts={biggestFirst(now, "lulucf")} components={components} year={year} />
        <p>Поглощение садов, вероятно, завышено. В расчёте коэффициент МГЭИК 2006 года, как в кадастре. С коэффициентом 2019 года сады области поглотили бы в 2025 году около 24 тыс. т.</p>
        <More title="Зелёный покров">
          <dl className="rows">
            <div><dt>Доля зелёного покрова с посевами</dt><dd>{now.vegetation_cover_pct === null ? "карты нет до 2017 года" : percent(now.vegetation_cover_pct / 100)}</dd></div>
            <div><dt>Индекс NDVI в пик сезона</dt><dd>{now.ndvi_p90 === null ? "нет данных до 2019 года" : now.ndvi_p90.toLocaleString("ru-RU", { maximumFractionDigits: 2 })}</dd></div>
            <div><dt>Запас углерода в лесу</dt><dd>{now.biomass_stock_tc === null ? "карты нет до 2017 года" : mass(now.biomass_stock_tc)}</dd></div>
          </dl>
        </More>
      </section>

      <section id="electricity">
        <Heading icon={Zap} title="Электричество">{mass(electricity)}</Heading>
        <p>Не входит в сумму. Диапазон {range(now.gross_scope2_tco2e)}.</p>
        <PartList parts={biggestFirst(now, "scope_2")} components={components} year={year} />
      </section>

      <Trust {...{ passport, now }} plants={plants.filter((p) => isRegion || p.district_code === area.unit.code)} />
      <Advice />

      <section id="check">
        <Heading icon={FileSpreadsheet} title="Расчёт в Excel" />
        <p>Все районы и годы, с формулами.</p>
        <a className="button" href="/api/v1/workbook.xlsx" download><Download size={16} aria-hidden /> Скачать, 0,5 МБ</a>
      </section>

      <section id="sources" tabIndex={-1}>
        <Heading icon={BookOpen} title="Источники"><Tortoise pose="read" /></Heading>
        {passport && <Sources passport={passport} />}
      </section>
    </div>
  );
}

/** A figure kept apart from the total. Its name puts it on the map. */
const Fact = ({ icon: Icon, name, value, note, onShow }: { icon: LucideIcon; name: string; value: string; note: string; onShow?: () => void }) => (
  <div><dt><Icon size={14} aria-hidden /> {onShow ? <button type="button" onClick={onShow}>{name}</button> : name}</dt><dd><b>{value}</b><small>{note}</small></dd></div>
);

const More = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="more"><summary>{title} <ChevronDown size={16} aria-hidden className="chevron" /></summary>{children}</details>
);

/** Where the open district stands among the others. */
function place(areas: Area[], { unit }: Area, metric: Metric, year: number): string {
  const rows = ranked(areas, metric, year);
  const own = rows.findIndex((r) => r.unit.code === unit.code);
  return rows[own]!.value > 0 ? `${own + 1}-е место из ${rows.length}` : "здесь нет";
}

function Change({ area, year, onYear }: Pick<Props, "area" | "year" | "onYear">) {
  const [first, last] = [area.years[0]!, area.years.at(-1)!];
  const total = (y: typeof first) => y.gross_scope1_tco2e.value ?? 0;
  const share = total(last) / total(first) - 1;
  const amount = (y: typeof first, part: string) => y.parts.find((p) => p.scope === "scope_1" && p.part === part)?.tco2e ?? 0;
  const moved = Object.keys(PARTS).map((part) => ({ part, by: amount(last, part) - amount(first, part) })).sort((a, b) => Math.abs(b.by) - Math.abs(a.by)).slice(0, 2);
  return (
    <section id="years">
      <Heading icon={ChartColumn} title="Выбросы по годам">{share > 0 ? "+" : "−"}{percent(Math.abs(share))} с {first.year} года</Heading>
      <p>Главные изменения: {moved.map(({ part, by }) => `${PARTS[part]!.name.toLowerCase()} ${change(by)}`).join(", ")}.</p>
      <YearColumns area={area} year={year} onYear={onYear} />
    </section>
  );
}

function Trust({ passport, now, plants }: { passport?: Passport; now: AreaYear; plants: Plant[] }) {
  if (!passport) return <section id="trust" />;
  const reported = plants.flatMap((p) => p.years).filter((y) => y.year === now.year && y.data_tier > 1);
  const surveyed = reported.reduce((total, y) => total + y.scope1_tco2e, 0) / now.gross_scope1_tco2e.value!;
  const spread = (p: Slice) => (p.high ?? p.tco2e) - (p.low ?? p.tco2e);
  const parts = biggestFirst(now, "scope_1").sort((a, b) => spread(b) - spread(a));
  const top = Math.max(...parts.map((p) => p.high ?? p.tco2e));
  const [overlap] = passport.possible_overlaps;
  const gaps = passport.exclusions.map(({ subsector, reason }) => GAPS[subsector ?? ""] ?? [subsector ?? "", reason]);
  return (
    <section id="trust">
      <Heading icon={Gauge} title="Точность">{surveyed > 0 ? `${percent(surveyed)} по данным заводов` : "только оценки"}</Heading>
      <p>{surveyed > 0 && "Остальное оценено."} Чем шире полоса, тем меньше точность.</p>
      <ul className="spread">
        {parts.map(({ part, tco2e, low, high }) => {
          const { icon: Icon, ink, colour, name } = PARTS[part]!;
          const [from, to] = [low ?? tco2e, high ?? tco2e].map((v) => (100 * Math.max(0, v)) / top) as [number, number];
          return (
            <li key={part}>
              <span><Icon size={16} color={ink} aria-hidden /> {name}</span>
              <span className="track"><i style={{ marginLeft: `${from}%`, width: `${to - from}%`, background: colour }} /><u style={{ left: `${(100 * tco2e) / top}%` }} /></span>
              <small>{range({ value: tco2e, low, high })}</small>
            </li>
          );
        })}
      </ul>
      <More title={`Не учтено: ${passport.exclusions.length}`}>
        <div className="lead"><Tortoise pose="search" /><p>Нет данных по области: {gaps.filter(([, why]) => !why).map(([name]) => name.toLowerCase()).join(", ")}.</p></div>
        <dl className="table">{gaps.filter(([, why]) => why).map(([name, why]) => <div key={name}><dt>{name}</dt><dd>{why}</dd></div>)}</dl>
      </More>
      {overlap && overlap.up_to_tco2e > 0 && (
        <More title={`Возможный двойной счёт: до ${mass(overlap.up_to_tco2e)}`}>
          <p>Топливо машин на газе учтено в «Транспорте» и, возможно, ещё раз в «Газе». Ничего не вычтено.</p>
        </More>
      )}
    </section>
  );
}
