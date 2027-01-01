import { ClipboardList, Droplets } from "lucide-react";
import { Heading } from "./Heading";
import { t } from "./lang";
import { PARTS } from "./parts";

/** What to collect, most useful first, and the error in percent before and after. From docs/05-gap-closing-and-procurement.md, section 3. */
const ADVICE: {
  part: string;
  leak?: true;
  title: string;
  text: string;
  now: [error: number, label: string];
  after: number;
}[] = [
  {
    part: "transportation",
    title: t("Продажи топлива по районам", "Fuel sales by district"),
    text: t(
      "По чекам АЗС. Заодно станет видно, учтён ли газ для машин дважды.",
      "From filling station receipts. This would also show whether gas for cars is counted twice.",
    ),
    now: [36, "±36%"],
    after: 7,
  },
  {
    part: "stationary_energy",
    title: t("Показания счётчиков газа и света", "Gas and electricity meter readings"),
    text: t(
      "Суммы по районам и тарифам вместо деления по населению.",
      "Totals by district and tariff, instead of sharing by population.",
    ),
    now: [40, "±30–40%"],
    after: 5,
  },
  {
    part: "stationary_energy",
    leak: true,
    title: t("Баланс газовых сетей", "Balance of the gas networks"),
    text: t("Утечки, хищения и погрешность счётчиков отдельно.", "Leaks, theft and meter error counted separately."),
    now: [100, t("до +500%", "up to +500%")],
    after: 40,
  },
  {
    part: "afolu",
    title: t("Обследование скота", "Livestock survey"),
    text: t(
      "Вес, надои, корм и хранение навоза. Спутник этого не покажет.",
      "Weight, milk, feed and manure storage. Satellites cannot show these.",
    ),
    now: [30, "±30%"],
    after: 20,
  },
  {
    part: "cement",
    title: t("Отчёты цементных заводов", "Cement plant reports"),
    text: t("Клинкер и топливо за каждый год.", "Clinker and fuel for every year."),
    now: [10, "±7–10%"],
    after: 5,
  },
  {
    part: "forest",
    title: t("Замеры в лесах и садах", "Measurements in forests and orchards"),
    text: t(
      "Около 40 площадок в лесу и 60 садов с годом посадки.",
      "About 40 forest plots and 60 orchards with a known planting year.",
    ),
    now: [80, t("до +80%", "up to +80%")],
    after: 25,
  },
];

/** What would narrow the ranges. The same for every district. */
export const Advice = () => (
  <section id="advice">
    <Heading icon={ClipboardList} title={t("Рекомендации", "Recommendations")} />
    <p>{t("Погрешность сейчас и после, по нашей оценке.", "The error now and after, by our estimate.")}</p>
    <ol className="advice">
      {ADVICE.map(({ part, leak, title, text, now: [error, label], after }) => {
        const { colour, ink } = PARTS[part]!;
        const Icon = leak ? Droplets : PARTS[part]!.icon;
        return (
          <li key={title}>
            <Icon size={16} color={ink} aria-hidden />
            <div>
              <h3>{title}</h3>
              <p>{text}</p>
            </div>
            <dl>
              <div>
                <dt className="sr-only">{t("Сейчас", "Now")}</dt>
                <dd>
                  <i
                    style={{
                      width: `${error}%`,
                      background: colour,
                      opacity: 0.4,
                      maskImage:
                        leak && "linear-gradient(to right, #000 60%, transparent)" /* goes on past the chart */,
                    }}
                  />
                  {label}
                </dd>
              </div>
              <div>
                <dt className="sr-only">{t("После", "After")}</dt>
                <dd>
                  <i style={{ width: `${after}%`, background: colour }} />
                  <b>±{after}%</b>
                </dd>
              </div>
            </dl>
          </li>
        );
      })}
    </ol>
    <p>
      {t(
        "Метод подходит для всех 14 регионов страны. Запросить данные один раз для всех проще, чем по каждой области.",
        "The method works for all 14 regions of the country. One request for all of them is simpler than one for each region.",
      )}
    </p>
  </section>
);
