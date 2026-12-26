import { ChevronDown, Download, type LucideIcon, Scale, TreePine, User, Zap } from "lucide-react";
import type { Dispatch, ReactNode, SetStateAction } from "react";
import { type Area, type AreaYear, type Figure, type Passport, type Plant, REGION } from "./api";
import { Compare, ranked } from "./Compare";
import { areaName, change, mass, number, percent, shortName } from "./format";
import { EMITTED } from "./metrics";
import { biggestFirst, type Metric, PARTS } from "./parts";
import { Mix, PartList } from "./PartList";
import { Sources } from "./Sources";
import { Tortoise } from "./Tortoise";
import { usePassport } from "./usePassport";
import { GAPS } from "./words";
import { YearColumns } from "./YearColumns";

type Props = {
  areas: Area[]; area: Area; plants: Plant[]; metric: Metric; year: number;
  onArea: (code: string) => void; onYear: (year: number) => void; onLayer: Dispatch<SetStateAction<string>>;
};

/** One passport as answers to the questions its readers ask. Each heading is the answer. */
export function Story({ areas, area, plants, metric, year, onArea, onYear, onLayer }: Props) {
  const { passport, failed, isOld, retry } = usePassport(area.unit.code, year);
  const now = area.years.find((y) => y.year === year)!;
  const region = areas.find((a) => a.unit.code === REGION)!.years.find((y) => y.year === year)!;
  const isRegion = area.unit.code === REGION;
  const [emitted, electricity, land, net] = [now.gross_scope1_tco2e.value ?? 0, now.gross_scope2_tco2e.value ?? 0, now.lulucf_net_flux_tco2e.value ?? 0, now.net_territorial_tco2e.value ?? 0];
  const parts = biggestFirst(now, "scope_1");
  const components = passport?.components ?? [];
  const removed = Math.max(0, -land);

  return (
    <div className="story" aria-busy={isOld}>
      <section id="total">
        <p className="where">{areaName(area.unit)}, {year} год</p>
        <div className="answer">
          <h1>{mass(emitted)} <small>CO₂-экв.</small></h1>
          <p>прямых выбросов<br /><small>{between(now.gross_scope1_tco2e)}</small></p>
        </div>
        <Mix parts={parts} />
        {failed && <p role="alert">Расчёты не загрузились. <button type="button" onClick={retry}>Попробовать ещё раз</button></p>}
        <PartList parts={parts} components={components} year={year} onToggle={(part, isOpen) => onLayer((was) => (isOpen ? part : was === part ? "total" : was))} />
        <dl className="facts">
          <Fact icon={User} name="На жителя" value={`${number(now.tco2e_per_capita ?? 0)} т`} note={isRegion ? "без электричества" : `в области ${number(region.tco2e_per_capita ?? 0)} т`} onShow={() => onLayer("person")} />
          <Fact icon={TreePine} name="Деревья" value={mass(land)} note={`${percent(removed / emitted)} выбросов`} onShow={() => onLayer("trees")} />
          <Fact icon={Scale} name="Чистый баланс" value={mass(net)} note="выбросы и деревья" />
          <Fact icon={Zap} name="Электричество" value={mass(electricity)} note="считаем отдельно" onShow={() => onLayer("electricity")} />
        </dl>
      </section>

      <Change area={area} plants={plants} year={year} onYear={onYear} />

      <section id="districts">
        <h2><metric.icon size={20} aria-hidden /> {place(areas, area, metric, year)}</h2>
        <Compare areas={areas} metric={metric} year={year} selected={area.unit.code} onSelect={onArea} />
      </section>

      <section id="trees">
        <h2>Деревья забрали {mass(removed)}, это {percent(removed / emitted)} выбросов</h2>
        <div className="balance" role="img" aria-label={`Выбросы ${mass(emitted)}, поглощение ${mass(removed)}`}>
          <span>Выброшено</span><i style={{ width: "100%", background: EMITTED }} />
          <span>Поглощено</span><i style={{ width: `${(100 * removed) / emitted}%`, background: PARTS.orchards!.colour }} />
        </div>
        <p>Чистый баланс <b>{mass(net)}</b>, {between(now.net_territorial_tco2e)}. Хлопок, пшеница и люцерна не считаются: после уборки всё возвращается в воздух.</p>
        <PartList parts={biggestFirst(now, "lulucf")} components={components} year={year} />
        <More title="Сколько здесь зелени">
          <p>Это показатели природы. Из выбросов они не вычитаются.</p>
          <dl className="rows">
            <div><dt>Зелёный покров вместе с посевами</dt><dd>{now.vegetation_cover_pct === null ? "нет карты" : percent(now.vegetation_cover_pct / 100)}</dd></div>
            <div><dt>Индекс зелени NDVI в пик сезона</dt><dd>{now.ndvi_p90 === null ? "нет снимков до 2019 года" : now.ndvi_p90.toLocaleString("ru-RU", { maximumFractionDigits: 2 })}</dd></div>
            <div><dt>Углерод, накопленный в лесу</dt><dd>{now.biomass_stock_tc === null ? "нет карты" : mass(now.biomass_stock_tc)}</dd></div>
          </dl>
        </More>
      </section>

      <section id="electricity">
        <h2>Электричество добавило бы ещё {mass(electricity)}</h2>
        <p>Эти газы выходят на электростанциях, поэтому к балансу мы их не прибавляем. {sentence(between(now.gross_scope2_tco2e))}</p>
        <PartList parts={biggestFirst(now, "scope_2")} components={components} year={year} />
      </section>

      <Trust passport={passport} now={now} />

      <section id="check">
        <h2>Проверьте расчёт сами</h2>
        <p>В книге Excel все районы, годы и газы. Поменяйте любое исходное число, и всё пересчитается.</p>
        <a className="button" href="/api/v1/workbook.xlsx" download><Download size={18} aria-hidden /> Скачать расчёт, Excel, 0,5 МБ</a>
      </section>

      <section id="sources" tabIndex={-1}>
        <div className="lead"><Tortoise pose="read" /><div><h2>Источники</h2><p>Номера те же, что рядом с цифрами. Процент справа: какая часть выбросов посчитана по источнику.</p></div></div>
        {passport && <Sources passport={passport} />}
      </section>
    </div>
  );
}

const between = ({ low, high }: Figure) => (low === null || high === null ? "" : `вероятно, от ${mass(low)} до ${mass(high)}`);
const sentence = (s: string) => s && `${s[0]!.toUpperCase()}${s.slice(1)}.`;

/** A figure kept apart from the total. Its name puts it on the map. */
const Fact = ({ icon: Icon, name, value, note, onShow }: { icon: LucideIcon; name: string; value: string; note: string; onShow?: () => void }) => (
  <div><dt><Icon size={14} aria-hidden /> {onShow ? <button type="button" onClick={onShow}>{name}</button> : name}</dt><dd><b>{value}</b><small>{note}</small></dd></div>
);

const More = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="more"><summary>{title} <ChevronDown size={18} aria-hidden className="chevron" /></summary>{children}</details>
);

/** What the district comparison says, in one line. */
function place(areas: Area[], { unit }: Area, metric: Metric, year: number): string {
  const rows = ranked(areas, metric, year);
  if (unit.code === REGION) return `${metric.title}: больше всего ${shortName(rows[0]!.unit)}`;
  const own = rows.findIndex((r) => r.unit.code === unit.code);
  return `${metric.title}: ${rows[own]!.value > 0 ? `${own + 1}-е место из ${rows.length}` : "здесь нет"}`;
}

function Change({ area, plants, year, onYear }: Pick<Props, "area" | "plants" | "year" | "onYear">) {
  const [first, last] = [area.years[0]!, area.years.at(-1)!];
  const total = (y: typeof first) => y.gross_scope1_tco2e.value ?? 0;
  const share = total(last) / total(first) - 1;
  const amount = (y: typeof first, part: string) => y.parts.find((p) => p.scope === "scope_1" && p.part === part)?.tco2e ?? 0;
  const moved = Object.keys(PARTS).map((part) => ({ part, by: amount(last, part) - amount(first, part) })).sort((a, b) => Math.abs(b.by) - Math.abs(a.by)).slice(0, 2);
  return (
    <section id="years">
      <h2>{Math.abs(share) < 0.03 ? `С ${first.year} года выбросы почти не изменились` : `С ${first.year} года выбросы ${share > 0 ? "выросли" : "снизились"} ${share > 1 ? `в ${number(share + 1)} раза` : `на ${percent(Math.abs(share))}`}`}</h2>
      <p>Сильнее всего изменились {moved.map(({ part, by }) => `${PARTS[part]!.name.toLowerCase()} (${change(by)})`).join(" и ")}.</p>
      <YearColumns area={area} plants={plants} year={year} onYear={onYear} />
    </section>
  );
}

function Trust({ passport, now }: { passport?: Passport; now: AreaYear }) {
  if (!passport) return <section id="trust" />;
  const direct = passport.components.filter((c) => c.scope === "scope_1");
  const sum = (of: typeof direct) => of.reduce((total, c) => total + c.tco2e, 0);
  const surveyed = sum(direct.filter((c) => c.data_tier > 1)) / sum(direct);
  const estimated = biggestFirst(now, "scope_1").filter((p) => PARTS[p.part]!.better).slice(0, 3);
  const [overlap] = passport.possible_overlaps;
  return (
    <section id="trust">
      <h2>{surveyed > 0 ? `${percent(surveyed)} выбросов сообщили сами заводы, остальное мы оценили` : "Все цифры здесь оценены по статистике"}</h2>
      <h3>Что уточнит паспорт</h3>
      <dl className="rows">{estimated.map(({ part }) => { const { icon: Icon, ink, name, better } = PARTS[part]!; return <div key={part}><dt><Icon size={16} color={ink} aria-hidden /> {name}</dt><dd>{better}</dd></div>; })}</dl>
      <div className="lead"><Tortoise pose="search" /><p><b>Чего здесь нет.</b> Мы знаем о {passport.exclusions.length} пробелах. В сумму они не входят, и нулями мы их не считаем.</p></div>
      <More title="Показать пробелы">
        <dl className="gaps">{passport.exclusions.map(({ subsector, reason }) => { const [name, why] = GAPS[subsector ?? ""] ?? [subsector, reason]; return <div key={subsector}><dt>{name}</dt><dd>{why}</dd></div>; })}</dl>
      </More>
      {overlap && overlap.up_to_tco2e > 0 && (
        <More title={`Что могло попасть в счёт дважды: до ${mass(overlap.up_to_tco2e)}`}>
          <p>Машины на газе уже есть в строке «Транспорт». Если в статистику газа входят и заправки, их топливо посчитано ещё раз. Источники расходятся, поэтому мы ничего не вычли.</p>
        </More>
      )}
    </section>
  );
}
