import { BookOpen, ChevronDown, CircleHelp, Cloud, FileSpreadsheet, Gauge, Info, type LucideIcon } from "lucide-react";
import type { Area, Plant } from "./api";
import { Named } from "./Cite";
import { mass, percent, range } from "./format";
import { Heading } from "./Heading";
import { t } from "./lang";

/** What the latest runs moved, newest first. */
const CHANGES = [
  t("Диапазоны почв, садов, леса и электричества пересчитаны. Сами цифры не изменились.", "The ranges of soils, orchards, forest and electricity were worked out again. The figures themselves did not move."),
  t("Добавлен третий цементный завод в Фарише: +497 тыс. т в 2025 году.", "A third cement plant, in Forish, was added: +497 kt in 2025."),
  t("Коэффициент электросети теперь свой для каждого года: 0,569 т CO₂ на МВт·ч до 2023 года, 0,456 в 2025.", "The grid factor now changes by year: 0.569 t CO₂ per MWh to 2023, 0.456 in 2025."),
  t("Запас углерода в арчовом лесу снижен с 71,4 до 20,7 т/га.", "The carbon stock of juniper forest went down from 71.4 to 20.7 t/ha."),
  t("Места без оценки выбросов показаны на карте.", "Places without an estimate are shown on the map."),
];

type Props = { area: Area; region: Area; plants: Plant[]; year: number; missing?: number };

/** What the page is for, as the questions it answers. Each one leads to its section. */
export function About({ area, region, plants, year, missing }: Props) {
  const total = ({ years }: Area) => years.find((y) => y.year === year)!.gross_scope1_tco2e;
  const fromPlants = plants.flatMap((p) => p.years).filter((y) => y.year === year).reduce((sum, y) => sum + y.scope1_tco2e, 0) / total(region).value!;
  const questions: [href: string, icon: LucideIcon, question: string, answer: string][] = [
    ["#total", Cloud, t("Сколько выбросов?", "How much is emitted?"), mass(total(area).value ?? 0)],
    ["#trust", Gauge, t("Насколько это точно?", "How sure is that?"), range(total(area))],
    ["#trust", CircleHelp, t("Чего не хватает?", "What is missing?"), missing === undefined ? "" : t(`источников: ${missing}`, `${missing} sources`)],
    ["#sources", BookOpen, t("Откуда цифры?", "Where do the figures come from?"), t("значок книги у каждой", "a book beside each one")],
    ["#check", FileSpreadsheet, t("Как проверить?", "How can I check?"), t("в браузере или Excel", "in your browser or Excel")],
  ];
  return (
    <section id="about">
      <Heading icon={Info} title={t("Что здесь можно узнать", "What this page answers")} />
      <ul className="questions">
        {questions.filter(([href]) => href !== "#check" || !window.SNAPSHOT).map(([href, Icon, question, answer]) => (
          <li key={question}><a href={href}><Icon size={16} aria-hidden /> <span>{question}</span> <small>{answer}</small></a></li>
        ))}
      </ul>
      <details className="more">
        <summary>{t("Зачем нужен портал", "Why this portal exists")} <ChevronDown size={16} aria-hidden className="chevron" /></summary>
        <p><Named name={t("По закону об ограничении выбросов областные советы утверждают программы по выбросам и следят за ними.", "Under the law on limiting emissions, regional councils approve emissions programmes and monitor them.")} cites={[{ source: "law", place: t("статья 9", "Article 9"), what: t("Полномочия местных властей", "Powers of local authorities"), url: "https://lex.uz/ru/docs/7618153" }]} /> {t("Но кадастр страны не делит выбросы по областям, а архива по районам нет. Портал собирает его из открытых данных.", "But the national inventory has no split by region, and there is no archive by district. This portal builds one from open data.")}</p>
        <p>{t(
          <>В {year} году с конкретным заводом связаны {percent(fromPlants)} выбросов области. Остальное — итоги области, поделённые между районами.</>,
          <>In {year}, {percent(fromPlants)} of the region’s emissions are tied to a named plant. The rest are regional totals shared between districts.</>,
        )}</p>
        <p>{t("Метод рассчитан и на другие области: статистика уже есть по всем 14, точных границ районов пока нет.", "The method is designed to extend to other regions: the statistics already cover all 14, exact district borders do not yet.")}</p>
      </details>
      <details className="more">
        <summary>{t("Что изменилось 26 декабря 2026 года", "What changed on 26 December 2026")} <ChevronDown size={16} aria-hidden className="chevron" /></summary>
        <ul className="changes">{CHANGES.map((change) => <li key={change}>{change}</li>)}</ul>
      </details>
    </section>
  );
}
