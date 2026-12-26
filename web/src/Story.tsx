import { ChartColumn, ChevronDown, Download, FileSpreadsheet, Gauge, type LucideIcon, MapPin, Scale, TreePine, User, SlidersHorizontal, Zap } from "lucide-react";
import { type Dispatch, type ReactNode, type SetStateAction } from "react";
import { Advice } from "./Advice";
import { type Area, type AreaYear, type GridFactor, type Passport, type Plant, REGION, type Slice } from "./api";
import { Axis, lines, marksTo, unitFor } from "./Axis";
import { Compare, ranked } from "./Compare";
import { areaName, change, LOCALE, mass, number, people, percent, range, whole } from "./format";
import { FAMILIES, Family, SOURCES_FAMILY, useAddressedFamily } from "./Family";
import { Findings } from "./Findings";
import { Heading } from "./Heading";
import { Draft } from "./Info";
import { Method } from "./Method";
import { EMITTED } from "./metrics";
import { biggestFirst, type Metric, PARTS } from "./parts";
import { Mix, PartList } from "./PartList";
import { SourceList } from "./SourceList";
import { Timeline } from "./Timeline";
import { usePassport } from "./usePassport";
import { GAPS } from "./words";
import { YearColumns } from "./YearColumns";
import { LANG, t } from "./lang";

type Props = {
  areas: Area[]; area: Area; plants: Plant[]; grid: GridFactor[]; metric: Metric; year: number; pinned: string; isDraft: boolean;
  onArea: (code: string) => void; onYear: (year: number) => void; onPin: (plant: string, year: number) => void; onLayer: Dispatch<SetStateAction<string>>;
};

/** One passport, a subject to a section: the total, how it changed, where, and how far to trust it. */
export function Story({ areas, area, plants, grid, metric, year, pinned, isDraft, onArea, onYear, onPin, onLayer }: Props) {
  const { passport, failed, isOld, retry } = usePassport(area.unit.code, year);
  useAddressedFamily(!!passport);
  const now = area.years.find((y) => y.year === year)!;
  const wholeRegion = areas.find((a) => a.unit.code === REGION)!;
  const region = wholeRegion.years.find((y) => y.year === year)!;
  const isRegion = area.unit.code === REGION;
  const [emitted, electricity, land, net] = [now.gross_scope1_tco2e.value ?? 0, now.gross_scope2_tco2e.value ?? 0, now.lulucf_net_flux_tco2e.value ?? 0, now.net_territorial_tco2e.value ?? 0];
  const parts = biggestFirst(now, "scope_1");
  const components = passport?.components ?? [];
  const removed = Math.max(0, -land);
  const uptake = land > 0 ? change(land) : mass(removed);
  const isKnown = now.tco2e_per_capita && now.tco2e_per_km2;

  return (
    <div className="story" aria-busy={isOld}>
      <section id="total">
        <p className="where"><MapPin size={16} aria-hidden /> {areaName(area.unit)}, {year}{t(" год", "")} {isDraft && <Draft />} {isKnown && <small>{people(emitted / now.tco2e_per_capita!)}, {whole(emitted / now.tco2e_per_km2!)} {t("км²", "km²")}</small>}</p>
        <div className="answer">
          <h1>{mass(emitted)} <small>{t("CO₂-экв.", "CO₂e")}</small></h1>
          <p>{t("Прямые выбросы", "Direct emissions")}<br /><small>{t("диапазон", "range")} {range(now.gross_scope1_tco2e)}</small></p>
        </div>
        <Mix parts={parts} open={metric.key} />
        {failed && <p role="alert">{t("Расчёты не загрузились.", "The calculations did not load.")} <button type="button" onClick={retry}>{t("Повторить", "Try again")}</button></p>}
        <PartList parts={parts} components={components} year={year} onToggle={(part, isOpen) => onLayer((was) => (isOpen ? part : was === part ? "total" : was))} />
        <dl className="facts">
          <Fact icon={User} name={t("На жителя", "Per person")} value={mass1(now.tco2e_per_capita)} note={isRegion ? "" : `${t("в области", "region:")} ${mass1(region.tco2e_per_capita)}`} onShow={() => onLayer("person")} />
          <Fact icon={TreePine} name={t("Поглощение", "Uptake")} value={change(land)} note={land > 0 ? t("вырубка больше прироста", "more cleared than grown") : `${percent(removed / emitted)} ${t("выбросов", "of emissions")}`} onShow={() => onLayer("trees")} />
          <Fact icon={Scale} name={t("Чистый баланс", "Net balance")} value={mass(net)} note="" />
          <Fact icon={Zap} name={t("Электричество", "Electricity")} value={mass(electricity)} note={t("не входит в сумму", "not in the total")} onShow={() => onLayer("electricity")} />
        </dl>
      </section>

      <Family {...FAMILIES[1]!} pose="search">
        {isRegion && <Findings region={area} {...{ plants, grid, year, pinned, onPin }} />}
        <Change area={area} year={year} open={metric.key} onYear={onYear} />
        <Timeline {...{ area, plants, year, pinned, onPin }} />

        <section id="districts">
          <Heading icon={metric.icon} title={t(`${metric.title} по районам`, `${metric.title} by district`)}>{!isRegion && place(areas, area, metric, year)}</Heading>
          <Compare areas={areas} metric={metric} year={year} selected={area.unit.code} onSelect={onArea} />
        </section>

        <section id="trees">
          <Heading icon={TreePine} title={t("Поглощение", "Uptake")}>{change(land)}</Heading>
          <div className="balance" role="img" aria-label={`${t("Выбросы", "Emissions")} ${mass(emitted)}, ${t("поглощение", "uptake")} ${uptake}`}>
            <span>{t("Выбросы", "Emissions")}</span><i style={{ width: "100%", background: EMITTED }} /><b>{mass(emitted)}</b>
            <span>{t("Поглощение", "Uptake")}</span><i style={{ width: `${(100 * removed) / emitted}%`, background: PARTS.orchards!.colour }} /><b>{uptake}</b>
          </div>
          <p>{t("Чистый баланс", "Net balance")}: <b>{mass(net)}</b>, {t("диапазон", "range")} {range(now.net_territorial_tco2e)}.</p>
          <PartList parts={biggestFirst(now, "lulucf")} components={components} year={year} />
          <p>{t("Поглощение садов, вероятно, завышено. В расчёте коэффициент МГЭИК 2006 года, как в кадастре. С коэффициентом 2019 года сады области поглотили бы в 2025 году около 24 тыс. т.", "Orchard uptake is probably overstated. The calculation uses the IPCC factor of 2006, as the national inventory does. With the 2019 factor, the region’s orchards would have taken up about 24 kt in 2025.")}</p>
          <More title={t("Зелёный покров", "Green cover")}>
            <dl className="rows">
              <div><dt>{t("Доля зелёного покрова с посевами", "Green cover, crops included")}</dt><dd>{now.vegetation_cover_pct === null ? t("карты нет до 2017 года", "no map before 2017") : percent(now.vegetation_cover_pct / 100)}</dd></div>
              <div><dt>{t("Индекс NDVI в пик сезона", "NDVI at the peak of the season")}</dt><dd>{now.ndvi_p90 === null ? t("нет данных до 2019 года", "no data before 2019") : now.ndvi_p90.toLocaleString(LOCALE, { maximumFractionDigits: 2 })}</dd></div>
              <div><dt>{t("Запас углерода в лесу", "Carbon stock in forests")}</dt><dd>{now.biomass_stock_tc === null ? t("карты нет до 2017 года", "no map before 2017") : mass(now.biomass_stock_tc)}</dd></div>
            </dl>
          </More>
        </section>

        <section id="electricity">
          <Heading icon={Zap} title={t("Электричество", "Electricity")}>{mass(electricity)}</Heading>
          <p>{t("Не входит в сумму. Диапазон", "Not in the total. Range")} {range(now.gross_scope2_tco2e)}.</p>
          <PartList parts={biggestFirst(now, "scope_2")} components={components} year={year} />
        </section>

      </Family>

      <Family {...FAMILIES[2]!} pose="missing">
        <Trust {...{ passport, now }} plants={plants.filter((p) => isRegion || p.district_code === area.unit.code)} />
        <Advice />

        <Method />

        {!window.SNAPSHOT && <section id="check">
          <Heading icon={FileSpreadsheet} title={t("Проверьте расчёт", "Check the calculation")} />
          <p>{t("Меняйте числа прямо в браузере или скачайте Excel со всеми районами и годами.", "Change the numbers in your browser, or download every district and year in Excel.")}</p>
          <div className="buttons">
            <a className="button" href={`?view=recalculate&area=${area.unit.code}&year=${year}&lang=${LANG}`}><SlidersHorizontal size={16} aria-hidden /> {t("Пересчитать в браузере", "Recalculate in the browser")}</a>
            <a className="button" href={`/api/v1/workbook.xlsx?lang=${LANG}`} download><Download size={16} aria-hidden /> {t("Скачать Excel, 0,5 МБ", "Download Excel, 0.5 MB")}</a>
          </div>
        </section>}

      </Family>

      <Family {...SOURCES_FAMILY} pose="read">
        <section>{passport && <SourceList passport={passport} />}</section>
      </Family>
    </div>
  );
}

const mass1 = (tonnes: number | null) => `${number(tonnes ?? 0)}\u00a0${t("т", "t")}`;

/** A figure kept apart from the total. Its name puts it on the map. */
export const Fact = ({ icon: Icon, name, value, note, onShow }: { icon: LucideIcon; name: string; value: string; note: ReactNode; onShow?: () => void }) => (
  <div><dt><Icon size={14} aria-hidden /> {onShow ? <button type="button" onClick={onShow}>{name}</button> : name}</dt><dd><b>{value}</b><small>{note}</small></dd></div>
);

const More = ({ title, children }: { title: string; children: ReactNode }) => (
  <details className="more"><summary>{title} <ChevronDown size={16} aria-hidden className="chevron" /></summary>{children}</details>
);

/** Single dumps have no figure of their own, but their methane is in household waste: "included elsewhere" in the GPC standard. */
const isElsewhere = (e: Passport["exclusions"][number]) => e.subsector === "dump_sites";
const notEstimated = ({ exclusions }: Passport) => exclusions.filter((e) => !isElsewhere(e));

/** Where the open district stands among the others. */
function place(areas: Area[], { unit }: Area, metric: Metric, year: number): string {
  const rows = ranked(areas, metric, year);
  const own = rows.findIndex((r) => r.unit.code === unit.code);
  return rows[own]!.value !== 0 ? t(`${own + 1}-е место из ${rows.length}`, `No. ${own + 1} of ${rows.length}`) : t("здесь нет", "none here");
}

function Change({ area, year, open, onYear }: Pick<Props, "area" | "year" | "onYear"> & { open: string }) {
  const [first, last] = [area.years[0]!, area.years.at(-1)!];
  const total = (y: typeof first) => y.gross_scope1_tco2e.value ?? 0;
  const share = total(last) / total(first) - 1;
  const amount = (y: typeof first, part: string) => y.parts.find((p) => p.scope === "scope_1" && p.part === part)?.tco2e ?? 0;
  const moved = Object.keys(PARTS).map((part) => ({ part, by: amount(last, part) - amount(first, part) })).sort((a, b) => Math.abs(b.by) - Math.abs(a.by)).slice(0, 2);
  return (
    <section id="years">
      <Heading icon={ChartColumn} title={t("Выбросы по годам", "Emissions by year")}>{share > 0 ? "+" : "−"}{percent(Math.abs(share))} {t(`с ${first.year} года`, `since ${first.year}`)}</Heading>
      <p>{t("Главные изменения", "Largest changes")}: {moved.map(({ part, by }) => `${PARTS[part]!.name.toLowerCase()} ${change(by)}`).join(", ")}.</p>
      <YearColumns area={area} year={year} open={open} onYear={onYear} />
    </section>
  );
}

function Trust({ passport, now, plants }: { passport?: Passport; now: AreaYear; plants: Plant[] }) {
  if (!passport) return <section id="trust" />;
  const reported = plants.flatMap((p) => p.years).filter((y) => y.year === now.year && y.data_tier > 1);
  const surveyed = reported.reduce((total, y) => total + y.scope1_tco2e, 0) / now.gross_scope1_tco2e.value!;
  const spread = (p: Slice) => (p.high ?? p.tco2e) - (p.low ?? p.tco2e);
  const parts = biggestFirst(now, "scope_1").sort((a, b) => spread(b) - spread(a));
  const marks = marksTo(Math.max(...parts.map((p) => p.high ?? p.tco2e)));
  const top = marks.at(-1)!;
  const { by, unit } = unitFor(top);
  const [overlap] = passport.possible_overlaps;
  const gaps = notEstimated(passport).map(({ subsector, reason }) => GAPS[subsector ?? ""] ?? [subsector ?? "", reason]);
  return (
    <section id="trust">
      <Heading icon={Gauge} title={t("Точность", "Accuracy")}>{surveyed > 0 ? t(`${percent(surveyed)} по данным заводов`, `${percent(surveyed)} from plant data`) : t("только оценки", "estimates only")}</Heading>
      <p>{surveyed > 0 && t("Остальное оценено.", "The rest is estimated.")} {t("Чем шире полоса, тем меньше точность.", "The wider the bar, the less certain the figure.")}</p>
      <ul className="spread" style={lines(marks)}>
        {parts.map(({ part, tco2e, low, high }) => {
          const { icon: Icon, ink, colour, name } = PARTS[part]!;
          const [from, to] = [low ?? tco2e, high ?? tco2e].map((v) => (100 * Math.max(0, v)) / top) as [number, number];
          return (
            <li key={part}>
              <span><Icon size={16} color={ink} aria-hidden /> {name}</span>
              <span className="track lined"><i style={{ marginLeft: `${from}%`, width: `${to - from}%`, background: colour }} /><u style={{ left: `${(100 * tco2e) / top}%` }} /></span>
              <small>{range({ value: tco2e, low, high })}</small>
            </li>
          );
        })}
        <li aria-hidden="true"><small>{unit} {t("CO₂-экв.", "CO₂e")}</small><span className="track"><Axis marks={marks} by={by} /></span></li>
      </ul>
      <More title={`${t("Не учтено", "Not counted")}: ${gaps.length}`}>
        <p>{t("Нет данных по области", "No data for the region")}: {gaps.filter(([, why]) => !why).map(([name]) => name.toLowerCase()).join(", ")}.</p>
        <dl className="table">{gaps.filter(([, why]) => why).map(([name, why]) => <div key={name}><dt>{name}</dt><dd>{why}</dd></div>)}</dl>
        {passport.exclusions.some(isElsewhere) && <p><b>{GAPS.dump_sites![0]}:</b> {GAPS.dump_sites![1]}.</p>}
        <p className="fine">{t("По стандарту GPC: NE, «не оценено».", "In the GPC standard: NE, “not estimated”.")} {passport.exclusions.some(isElsewhere) && t("Свалки: IE, «учтено в другом месте».", "Dumps are IE, “included elsewhere”.")}</p>
      </More>
      {overlap && overlap.up_to_tco2e > 0 && (
        <More title={`${t("Возможный двойной счёт: до", "Possible double counting: up to")} ${mass(overlap.up_to_tco2e)}`}>
          <p>{t("Топливо машин на газе учтено в «Транспорте» и, возможно, ещё раз в «Газе». Ничего не вычтено.", "Fuel of gas-powered cars is counted in Transport and possibly again in Gas. Nothing is subtracted.")}</p>
        </More>
      )}
    </section>
  );
}
