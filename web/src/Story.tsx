import { Download, FileSpreadsheet, MapPin, Scale, SlidersHorizontal, TreePine, User, Zap } from "lucide-react";
import { Advice } from "./Advice";
import { type Area, type GridFactor, type Plant, REGION, yearOf } from "./api";
import { Change } from "./Change";
import { Compare, ranked } from "./Compare";
import { Fact } from "./Fact";
import { FAMILIES, Family, SOURCES_FAMILY, useAddressedFamily } from "./Family";
import { Findings } from "./Findings";
import { areaName, change, fewTonnes, mass, people, percent, range, whole } from "./format";
import { Heading } from "./Heading";
import { Draft } from "./Info";
import { LANG, t } from "./lang";
import { Method } from "./Method";
import { Mix, PartList } from "./PartList";
import { biggestFirst, type Metric } from "./parts";
import { SourceList } from "./SourceList";
import { Timeline } from "./Timeline";
import { Trust } from "./Trust";
import { Uptake } from "./Uptake";
import { usePassport } from "./usePassport";

type Props = {
  areas: Area[];
  area: Area;
  plants: Plant[];
  grid: GridFactor[];
  metric: Metric;
  year: number;
  pinned: string;
  isDraft: boolean;
  onArea: (code: string) => void;
  onYear: (year: number) => void;
  onPin: (plant: string, year: number) => void;
  onLayer: (layer: string) => void;
  onLeave: (part: string) => void;
};

/** One passport, a subject to a section: the total, how it changed, where, and how far to trust it. */
export function Story({
  areas,
  area,
  plants,
  grid,
  metric,
  year,
  pinned,
  isDraft,
  onArea,
  onYear,
  onPin,
  onLayer,
  onLeave,
}: Props) {
  const { passport, failed, isOld, retry } = usePassport(area.unit.code, year);
  useAddressedFamily(!!passport);
  const now = yearOf(area, year);
  const wholeRegion = areas.find((a) => a.unit.code === REGION)!;
  const region = yearOf(wholeRegion, year);
  const isRegion = area.unit.code === REGION;
  const [emitted, electricity, land, net] = [
    now.gross_scope1_tco2e.value ?? 0,
    now.gross_scope2_tco2e.value ?? 0,
    now.lulucf_net_flux_tco2e.value ?? 0,
    now.net_territorial_tco2e.value ?? 0,
  ];
  const parts = biggestFirst(now, "scope_1");
  const components = passport?.components ?? [];
  const removed = Math.max(0, -land);
  const isKnown = now.tco2e_per_capita && now.tco2e_per_km2;

  return (
    <div className="story" aria-busy={isOld}>
      <section id="total">
        <p className="where">
          <MapPin size={16} aria-hidden /> {areaName(area.unit)}, {year}
          {t(" год", "")} {isDraft && <Draft />}{" "}
          {isKnown && (
            <small>
              {people(emitted / now.tco2e_per_capita!)}, {whole(emitted / now.tco2e_per_km2!)} {t("км²", "km²")}
            </small>
          )}
        </p>
        <div className="answer">
          <h1>
            {mass(emitted)} <small>{t("CO₂-экв.", "CO₂e")}</small>
          </h1>
          <p>
            {t("Прямые выбросы", "Direct emissions")}
            <br />
            <small>
              {t("диапазон", "range")} {range(now.gross_scope1_tco2e)}
            </small>
          </p>
        </div>
        <Mix parts={parts} open={metric.key} />
        {failed && (
          <p role="alert">
            {t("Расчёты не загрузились.", "The calculations did not load.")}{" "}
            <button type="button" onClick={retry}>
              {t("Повторить", "Try again")}
            </button>
          </p>
        )}
        <PartList
          parts={parts}
          components={components}
          year={year}
          onToggle={(part, isOpen) => (isOpen ? onLayer : onLeave)(part)}
        />
        <dl className="facts">
          <Fact
            icon={User}
            name={t("На жителя", "Per person")}
            value={fewTonnes(now.tco2e_per_capita ?? 0)}
            note={isRegion ? "" : `${t("в области", "region:")} ${fewTonnes(region.tco2e_per_capita ?? 0)}`}
            onShow={() => onLayer("person")}
          />
          <Fact
            icon={TreePine}
            name={t("Поглощение", "Uptake")}
            value={change(land)}
            note={
              land > 0
                ? t("вырубка больше прироста", "more cleared than grown")
                : `${percent(removed / emitted)} ${t("выбросов", "of emissions")}`
            }
            onShow={() => onLayer("trees")}
          />
          <Fact icon={Scale} name={t("Чистый баланс", "Net balance")} value={mass(net)} note="" />
          <Fact
            icon={Zap}
            name={t("Электричество", "Electricity")}
            value={mass(electricity)}
            note={t("не входит в сумму", "not in the total")}
            onShow={() => onLayer("electricity")}
          />
        </dl>
      </section>

      <Family {...FAMILIES[1]!} pose="search">
        {isRegion && <Findings region={area} {...{ plants, grid, year, pinned, onPin }} />}
        <Change area={area} year={year} open={metric.key} onYear={onYear} />
        <Timeline {...{ area, plants, year, pinned, onPin }} />

        <section id="districts">
          <Heading icon={metric.icon} title={t(`${metric.title} по районам`, `${metric.title} by district`)}>
            {!isRegion && place(areas, area, metric, year)}
          </Heading>
          <Compare areas={areas} metric={metric} year={year} selected={area.unit.code} onSelect={onArea} />
        </section>

        <Uptake now={now} components={components} />

        <section id="electricity">
          <Heading icon={Zap} title={t("Электричество", "Electricity")}>
            {mass(electricity)}
          </Heading>
          <p>
            {t("Диапазон", "Range")} {range(now.gross_scope2_tco2e)}.
          </p>
          <PartList parts={biggestFirst(now, "scope_2")} components={components} year={year} />
        </section>
      </Family>

      <Family {...FAMILIES[2]!} pose="missing">
        <Trust {...{ passport, now }} plants={plants.filter((p) => isRegion || p.district_code === area.unit.code)} />
        <Advice />

        <Method />

        {!window.SNAPSHOT && (
          <section id="check">
            <Heading icon={FileSpreadsheet} title={t("Проверьте расчёт", "Check the calculation")} />
            <div className="buttons">
              <a className="button" href={`?view=recalculate&area=${area.unit.code}&year=${year}&lang=${LANG}`}>
                <SlidersHorizontal size={16} aria-hidden /> {t("Пересчитать в браузере", "Recalculate in the browser")}
              </a>
              <a className="button" href={`/api/v1/workbook.xlsx?lang=${LANG}`} download>
                <Download size={16} aria-hidden /> {t("Скачать Excel, 0,5 МБ", "Download Excel, 0.5 MB")}
              </a>
            </div>
          </section>
        )}
      </Family>

      <Family {...SOURCES_FAMILY} pose="read">
        <section>{passport && <SourceList passport={passport} />}</section>
      </Family>
    </div>
  );
}

/** Where the open district stands among the others. */
function place(areas: Area[], { unit }: Area, metric: Metric, year: number): string {
  const rows = ranked(areas, metric, year);
  const own = rows.findIndex((r) => r.unit.code === unit.code);
  return rows[own]!.value !== 0
    ? t(`${own + 1}-е место из ${rows.length}`, `No. ${own + 1} of ${rows.length}`)
    : t("здесь нет", "none here");
}
