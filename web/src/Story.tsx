import { ChevronDown, Download } from "lucide-react";
import type { ReactNode } from "react";
import { type Area, type AreaYear, type Figure, type Passport, type Plant, REGION } from "./api";
import { Compare, ranked } from "./Compare";
import { areaName, change, mass, number, percent } from "./format";
import { EMITTED, PER_PERSON, TOTAL, TREES } from "./metrics";
import { biggestFirst, PARTS } from "./parts";
import { PartList } from "./PartList";
import { Sources } from "./Sources";
import { Tortoise } from "./Tortoise";
import { usePassport } from "./usePassport";
import { GAPS } from "./words";
import { YearColumns } from "./YearColumns";

type Props = {
  areas: Area[]; area: Area; plants: Plant[]; year: number; perPerson: boolean;
  onArea: (code: string) => void; onYear: (year: number) => void; onPerPerson: (on: boolean) => void; onPart: (part: string, isOpen: boolean) => void;
};

/** One passport as answers to the questions its readers ask. Each heading is the answer. */
export function Story({ areas, area, plants, year, perPerson, onArea, onYear, onPerPerson, onPart }: Props) {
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
        <h1>{mass(emitted)} <small>CO₂-экв.</small></h1>
        <p>Столько парниковых газов вышло в воздух {isRegion ? "в области" : "на этой территории"}. {between(now.gross_scope1_tco2e)}</p>
        <dl className="facts">
          <Fact name="На жителя" value={`${number(now.tco2e_per_capita ?? 0)} т`} note={isRegion ? "без электроэнергии" : `в области ${number(region.tco2e_per_capita ?? 0)} т`} href="#districts" />
          {!isRegion && <Fact name="Доля в области" value={percent(emitted / (region.gross_scope1_tco2e.value ?? 1))} note="прямых выбросов" href="#districts" />}
          <Fact name="Чистый баланс" value={mass(net)} note="вместе с деревьями" href="#trees" />
          <Fact name="Электроэнергия" value={mass(electricity)} note="считается отдельно" href="#electricity" />
        </dl>
      </section>

      <section id="parts">
        <h2>На первом месте {PARTS[parts[0]!.part]!.name.toLowerCase()}: {percent(parts[0]!.tco2e / emitted)}</h2>
        <p>Откройте строку, чтобы увидеть расчёт. Маленькие номера ведут к источнику каждой цифры.</p>
        {failed && <p role="alert">Расчёты не загрузились. <button type="button" onClick={retry}>Попробовать ещё раз</button></p>}
        <PartList parts={parts} components={components} year={year} onToggle={onPart} />
      </section>

      <Change area={area} plants={plants} year={year} onYear={onYear} />

      <section id="districts">
        <h2>{place(areas, area, perPerson, year)}</h2>
        <fieldset className="switch">
          <legend className="sr-only">Сравнить районы</legend>
          <label><input type="radio" name="compare" checked={!perPerson} onChange={() => onPerPerson(false)} />Всего</label>
          <label><input type="radio" name="compare" checked={perPerson} onChange={() => onPerPerson(true)} />На жителя</label>
        </fieldset>
        <Compare areas={areas} metric={perPerson ? PER_PERSON : TOTAL} year={year} selected={area.unit.code} onSelect={onArea} />
      </section>

      <section id="trees">
        <h2>Деревья забрали {mass(removed)}, это {percent(removed / emitted)} выбросов</h2>
        <div className="balance" role="img" aria-label={`Выбросы ${mass(emitted)}, поглощение ${mass(removed)}`}>
          <i style={{ width: "100%", background: EMITTED }} /><span>{mass(emitted)} выброшено</span>
          <i style={{ width: `${(100 * removed) / emitted}%`, background: TREES.colour }} /><span>{mass(removed)} поглощено</span>
        </div>
        <p>Чистый баланс: <b>{mass(net)}</b>. {between(now.net_territorial_tco2e)}</p>
        <p>Хлопок, пшеница и люцерна в счёт не идут. Всё, что они взяли за сезон, возвращается в воздух после уборки.</p>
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
        <h2>Электроэнергия добавила бы ещё {mass(electricity)}</h2>
        <p>Эти газы выходят на электростанциях, а не там, где горит свет. Поэтому мы показываем их отдельно и не прибавляем к балансу. {between(now.gross_scope2_tco2e)}</p>
        <PartList parts={biggestFirst(now, "scope_2")} components={components} year={year} />
      </section>

      <Trust passport={passport} now={now} />

      <section id="check">
        <h2>Проверьте расчёт сами</h2>
        <p>В книге Excel есть все районы, годы и газы. Каждый итог там — формула, рядом стоит число из паспорта. Поменяйте любое исходное число, и всё пересчитается.</p>
        <a className="button" href="/api/v1/workbook.xlsx" download><Download size={18} aria-hidden /> Скачать расчёт, Excel, 0,5 МБ</a>
      </section>

      <section id="sources" tabIndex={-1}>
        <div className="lead"><Tortoise pose="read" /><div><h2>Источники</h2><p>Номера те же, что рядом с цифрами. Процент показывает, какая часть прямых выбросов посчитана по этому источнику.</p></div></div>
        {passport && <Sources passport={passport} />}
      </section>
    </div>
  );
}

const between = ({ low, high }: Figure) => (low === null || high === null ? "" : `Вероятный диапазон: от ${mass(low)} до ${mass(high)}.`);

const Fact = ({ name, value, note, href }: { name: string; value: string; note: string; href: string }) => (
  <div><dt><a href={href}>{name}</a></dt><dd><b>{value}</b><small>{note}</small></dd></div>
);

const More = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="more"><summary>{title} <ChevronDown size={18} aria-hidden className="chevron" /></summary>{children}</details>
);

/** What the district comparison says, in one line. */
function place(areas: Area[], { unit }: Area, perPerson: boolean, year: number): string {
  const rows = ranked(areas, perPerson ? PER_PERSON : TOTAL, year);
  const measure = perPerson ? "по выбросам на жителя" : "по выбросам";
  if (unit.code === REGION) return `${areaName(rows[0]!.unit)} на первом месте ${measure}`;
  return `${areaName(unit)}: ${rows.findIndex((r) => r.unit.code === unit.code) + 1}-е место из ${rows.length} ${measure}`;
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
      <p>Сильнее всего изменились {moved.map(({ part, by }) => `${PARTS[part]!.name.toLowerCase()} (${change(by)})`).join(" и ")}. Нажмите на столбец, чтобы открыть его год.</p>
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
      <div className="split" aria-hidden="true"><i style={{ flexGrow: surveyed }} /><i style={{ flexGrow: 1 - surveyed }} /></div>
      <h3>Какие данные уточнят паспорт</h3>
      <dl className="rows">{estimated.map(({ part }) => <div key={part}><dt>{PARTS[part]!.name}</dt><dd>{PARTS[part]!.better}</dd></div>)}</dl>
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
