import { ClipboardList, Droplets } from "lucide-react";
import { Heading } from "./Heading";
import { PARTS } from "./parts";

/** What to collect, most useful first, and the error in percent before and after. From docs/05-gap-closing-and-procurement.md, section 3. */
const ADVICE: { part: string; leak?: true; title: string; text: string; now: [error: number, label: string]; after: number }[] = [
  { part: "transportation", title: "Продажи топлива по районам", text: "По чекам АЗС. Заодно станет видно, учтён ли газ для машин дважды.", now: [36, "±36%"], after: 7 },
  { part: "stationary_energy", title: "Показания счётчиков газа и света", text: "Суммы по районам и тарифам вместо деления по населению.", now: [40, "±30–40%"], after: 5 },
  { part: "stationary_energy", leak: true, title: "Баланс газовых сетей", text: "Утечки, хищения и погрешность счётчиков отдельно.", now: [100, "до +500%"], after: 40 },
  { part: "afolu", title: "Обследование скота", text: "Вес, надои, корм и хранение навоза. Спутник этого не покажет.", now: [30, "±30%"], after: 20 },
  { part: "cement", title: "Отчёты цементных заводов", text: "Клинкер и топливо за каждый год.", now: [10, "±7–10%"], after: 5 },
  { part: "forest", title: "Замеры в лесах и садах", text: "Около 40 площадок в лесу и 60 садов с годом посадки.", now: [80, "до +80%"], after: 25 },
];

/** What would narrow the ranges. The same for every district. */
export const Advice = () => (
  <section id="advice">
    <Heading icon={ClipboardList} title="Рекомендации" />
    <p>Эти данные сильнее всего уточнят расчёт. Полосы показывают погрешность сейчас и после, по нашей оценке.</p>
    <ol className="advice">
      {ADVICE.map(({ part, leak, title, text, now: [error, label], after }) => {
        const { colour, ink } = PARTS[part]!;
        const Icon = leak ? Droplets : PARTS[part]!.icon;
        return (
          <li key={title}>
            <Icon size={16} color={ink} aria-hidden />
            <div><h3>{title}</h3><p>{text}</p></div>
            <dl>
              <div><dt className="sr-only">Сейчас</dt><dd><i style={{ width: `${error}%`, background: colour, opacity: 0.4 }} />{label}</dd></div>
              <div><dt className="sr-only">После</dt><dd><i style={{ width: `${after}%`, background: colour }} /><b>±{after}%</b></dd></div>
            </dl>
          </li>
        );
      })}
    </ol>
    <p>Метод подходит для всех 14 регионов страны. Запросить данные один раз для всех проще, чем по каждой области.</p>
  </section>
);
