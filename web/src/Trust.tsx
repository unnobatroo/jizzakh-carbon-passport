import { Gauge } from "lucide-react";
import type { AreaYear, Passport, Plant, Slice } from "./api";
import { Axis, lines, marksTo, unitFor } from "./Axis";
import { mass, percent, range } from "./format";
import { Heading } from "./Heading";
import { More } from "./More";
import { biggestFirst, PARTS } from "./parts";
import { GAPS } from "./words";
import { t } from "./lang";

/** Single dumps have no figure of their own, but their methane is in household waste: "included elsewhere" in the GPC standard. */
const isElsewhere = (e: Passport["exclusions"][number]) => e.subsector === "dump_sites";
const notEstimated = ({ exclusions }: Passport) => exclusions.filter((e) => !isElsewhere(e));

/** How far to trust the figures: their ranges, what is not counted, and what may be counted twice. */
export function Trust({ passport, now, plants }: { passport?: Passport; now: AreaYear; plants: Plant[] }) {
  if (!passport) return <section id="trust" />;
  const reported = plants.flatMap((p) => p.years).filter((y) => y.year === now.year && y.data_tier > 1);
  const surveyed = reported.reduce((total, y) => total + y.scope1_tco2e, 0) / now.gross_scope1_tco2e.value!;
  const spread = (p: Slice) => (p.high ?? p.tco2e) - (p.low ?? p.tco2e);
  const parts = biggestFirst(now, "scope_1").sort((a, b) => spread(b) - spread(a));
  const marks = marksTo(Math.max(...parts.map((p) => p.high ?? p.tco2e)));
  const top = marks.at(-1)!;
  const { by, unit } = unitFor(top);
  const [overlap] = passport.possible_overlaps;
  const gaps = notEstimated(passport).map(
    ({ subsector, reason }) => GAPS[subsector ?? ""] ?? [subsector ?? "", reason],
  );
  return (
    <section id="trust">
      <Heading icon={Gauge} title={t("Точность", "Accuracy")}>
        {surveyed > 0
          ? t(`${percent(surveyed)} по данным заводов`, `${percent(surveyed)} from plant data`)
          : t("только оценки", "estimates only")}
      </Heading>
      <ul className="spread" style={lines(marks)}>
        {parts.map(({ part, tco2e, low, high }) => {
          const { icon: Icon, ink, colour, name } = PARTS[part]!;
          const [from, to] = [low ?? tco2e, high ?? tco2e].map((v) => (100 * Math.max(0, v)) / top) as [number, number];
          return (
            <li key={part}>
              <span>
                <Icon size={16} color={ink} aria-hidden /> {name}
              </span>
              <span className="track lined">
                <i style={{ marginLeft: `${from}%`, width: `${to - from}%`, background: colour }} />
                <u style={{ left: `${(100 * tco2e) / top}%` }} />
              </span>
              <small>{range({ value: tco2e, low, high })}</small>
            </li>
          );
        })}
        <li aria-hidden="true">
          <small>
            {unit} {t("CO₂-экв.", "CO₂e")}
          </small>
          <span className="track">
            <Axis marks={marks} by={by} />
          </span>
        </li>
      </ul>
      <More title={`${t("Не учтено", "Not counted")}: ${gaps.length}`}>
        <p>
          {t("Нет данных по области", "No data for the region")}:{" "}
          {gaps
            .filter(([, why]) => !why)
            .map(([name]) => name.toLowerCase())
            .join(", ")}
          .
        </p>
        <dl className="table">
          {gaps
            .filter(([, why]) => why)
            .map(([name, why]) => (
              <div key={name}>
                <dt>{name}</dt>
                <dd>{why}</dd>
              </div>
            ))}
        </dl>
        {passport.exclusions.some(isElsewhere) && (
          <p>
            <b>{GAPS.dump_sites![0]}:</b> {GAPS.dump_sites![1]}.
          </p>
        )}
        <p className="fine">
          {t("По стандарту GPC: NE, «не оценено».", "In the GPC standard: NE, “not estimated”.")}{" "}
          {passport.exclusions.some(isElsewhere) &&
            t("Свалки: IE, «учтено в другом месте».", "Dumps are IE, “included elsewhere”.")}
        </p>
      </More>
      {overlap && overlap.up_to_tco2e > 0 && (
        <More
          title={`${t("Возможный двойной счёт: до", "Possible double counting: up to")} ${mass(overlap.up_to_tco2e)}`}
        >
          <p>
            {t(
              "Топливо машин на газе учтено в «Транспорте» и, возможно, ещё раз в «Газе». Ничего не вычтено.",
              "Fuel of gas-powered cars is counted in Transport and possibly again in Gas. Nothing is subtracted.",
            )}
          </p>
        </More>
      )}
      {/* The figures are checked by test_the_open_question_about_kiln_gas in tests/test_run.py. */}
      <More title={t("Открытый вопрос: газ цементных заводов", "Open question: gas of the cement plants")}>
        <p>
          {t(
            "Мы считаем, что заводы Jizzakh Cement Plant, построенный AMMC, и Huaxin покупали газ у областного поставщика. Поэтому газ их печей вычтен из остального газа области. Если завод получал газ напрямую, выбросы области занижены:",
            "We assume that two plants, Huaxin and the AMMC-built Jizzakh Cement Plant, bought their gas from the regional supplier. So the gas of their kilns is taken out of the region’s other gas. If a plant got its gas directly, the region’s emissions are too low:",
          )}
        </p>
        <ul>
          <li>
            {t(
              "AMMC: на 148–190 тыс. т в год в 2015–2023 годах, на 87 тыс. т в 2024 году;",
              "AMMC: by 148–190 kt a year in 2015–2023, and by 87 kt in 2024;",
            )}
          </li>
          <li>
            {t(
              "Huaxin: на 72 тыс. т в 2020 году, на 190 тыс. т в 2021 году.",
              "Huaxin: by 72 kt in 2020, and by 190 kt in 2021.",
            )}
          </li>
        </ul>
        <p>
          {t(
            "На 2025 год это не влияет: печи на газе уже не работали.",
            "This does not affect 2025: no kiln burned gas by then.",
          )}
        </p>
      </More>
    </section>
  );
}
