import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";
import type { Calculation, Step } from "./api";
import { Named, Places } from "./Cite";
import { exact, exactPercent, mass, whole } from "./format";
import { amountOf, type Group, heatOf, inSoldUnits, type Item, perOne, unitOf, withoutHeat } from "./groups";
import {
  type Cite as Origin,
  countCites,
  factorCites,
  inputCites,
  shareCites,
  stepCites,
  warmingCite,
} from "./sources";
import { gasName, sharedBy, stepName, unitName } from "./words";
import { t } from "./lang";

type Props = { group: Group; year: number };

/** One row of a part: an equation that reads left to right, and opens to where its two numbers come from. */
export function Formula({ group, exclusive, year }: Props & { exclusive: string }) {
  return (
    <details className="formula" name={exclusive}>
      <summary>
        <span className="name">{group.name}</span>
        <Factors {...group} />
        <span className="sum">
          <i>=</i> <b>{mass(Math.abs(group.tco2e))}</b>
        </span>
        <ChevronDown size={16} aria-hidden className="chevron" />
      </summary>
      <Origins group={group} year={year} />
    </details>
  );
}

/** The only row of a part. The part has already given its name and its result. */
export const OnlyFormula = ({ group, year }: Props) => (
  <div className="formula">
    <p className="equation">
      <Factors {...group} />
    </p>
    <Origins group={group} year={year} />
  </div>
);

function Factors({ amount, unit, tco2e }: Group) {
  const [figure, counted] = amountOf(amount, unit);
  return (
    <>
      <span className="count">
        {figure} <small>{counted}</small>
      </span>
      <span className="each">
        <i>×</i> {perOne(tco2e / amount, unit)}
        <small>{unitOf(unit).per}</small>
      </span>
    </>
  );
}

function Origins({ group, year }: Props) {
  const [first] = group.items;
  if (first!.component.subsector === "forest")
    return (
      <div className="origins">
        <Terms terms={stepTerms(first!, [...first!.calculation.quantity, ...first!.calculation.rate], year)} />
      </div>
    );
  return (
    <div className="origins">
      <Count group={group} year={year} />
      <Each group={group} year={year} />
    </div>
  );
}

/** Where the count comes from: a regional figure, and this district's share of it. A count taken as it stands needs only its source. */
function Count({ group: { items, amount, unit }, year }: Props) {
  const { component, calculation } = items[0]!;
  const { region_activity, shared_by } = calculation;
  const region = region_activity === null ? null : inSoldUnits(calculation, region_activity);
  const isShared = region !== null && shared_by !== null && amount < region * 0.9999;
  const steps = withoutHeat(calculation);
  const cites = steps.length ? steps.flatMap((s) => stepCites(s, component.subsector)) : countCites(component);
  const name = t("Количество", "Amount");
  if (!isShared && steps.length < 2)
    return (
      <Row name={name}>
        <Places cites={cites} />
      </Row>
    );
  const terms = steps.length > 1 ? stepTerms(items[0]!, steps, year) : [];
  if (isShared) {
    const [value, counted] = amountOf(region, unit);
    if (!terms.length) terms.push({ name: t("В области", "In the region"), value, unit: counted, cites });
    terms.push({
      op: "x",
      name: t("Доля района", "District’s share"),
      note: sharedBy(shared_by),
      value: exactPercent(amount / region),
      cites: shareCites(shared_by),
    });
  }
  return (
    <Row name={name}>
      <Terms terms={terms} />
    </Row>
  );
}

/** What one unit gives: a line for each process and gas, adding up to the figure in the equation. */
function Each({ group: { items, amount, unit, tco2e }, year }: Props) {
  const only = items.length === 1 ? items[0]! : null;
  const name = `${t("На", "Per")} ${unitOf(unit).one}`;
  if (only)
    return (
      <Row name={name}>
        <Terms terms={onlyTerms(only, amount, unit, year)} />
      </Row>
    );
  const largest = [...items].sort((a, b) => Math.abs(b.calculation.tco2e) - Math.abs(a.calculation.tco2e));
  const heat = heatOf(items[0]!.calculation);
  const warming = [
    ...new Map(
      items.filter((i) => isWarming(i.calculation)).map((i) => [i.calculation.gas, warmingOf(i.calculation)]),
    ).values(),
  ];
  return (
    <div className="gases">
      <div className="gas">
        <h3>{name}</h3>
        {warming.length > 0 && (
          <span className="each">
            <Named name={t("ПГП", "GWP")} cites={warming} />
          </span>
        )}
      </div>
      {heat && (
        <div className="gas heat">
          <span>
            <Named name={stepName(heat.name)} cites={stepCites(heat, items[0]!.component.subsector)} />
          </span>
          <span className="count">
            {exact(heat.value)} <small>{unitName(heat.unit)}</small>
          </span>
        </div>
      )}
      {largest.map((item) => (
        <Gas
          key={item.component.subsector + item.calculation.gas}
          item={item}
          amount={amount}
          unit={unit}
          isSmall={item.calculation.tco2e < tco2e * 0.01}
          year={year}
        />
      ))}
    </div>
  );
}

/** Whether the tonnes of a gas are still to be turned into tonnes of CO₂. Some sources state them as CO₂ already. */
const isWarming = ({ gas, gwp100, rate }: Calculation) =>
  gas !== "CO2e" && (gwp100 ?? 1) > 1 && !rate.some((s) => s.unit === "t CO2e");
const warmingOf = ({ gas, gwp100 }: Calculation) => warmingCite(gas, gwp100!);

/** The only gas of a row: its steps, or its plain factor. */
function onlyTerms(item: Item, amount: number, unit: string, year: number): Term[] {
  const { component, calculation: c, label } = item;
  const gas = gasName(c.gas);
  const terms = c.rate.length
    ? stepTerms(item, c.rate, year)
    : [
        {
          name: label ? `${label}, ${gas}` : gas,
          value: perOne(c.tco2e / (c.gwp100 ?? 1) / amount, unit),
          cites: c.factor ? factorCites(component.subsector, c) : inputCites(component),
        },
      ];
  if (isWarming(c))
    terms.push({ op: "x", name: `${t("ПГП", "GWP")} ${gas}`, value: whole(c.gwp100!), cites: [warmingOf(c)] });
  return terms;
}

/** One line a gas, under the columns of the equation: how much of it, times its warming, equals CO₂. */
function Gas({
  item,
  amount,
  unit,
  isSmall,
  year,
}: {
  item: Item;
  amount: number;
  unit: string;
  isSmall: boolean;
  year: number;
}) {
  const { component, calculation: c, label } = item;
  const gas = gasName(c.gas);
  const each = c.tco2e / amount;
  const cites = c.factor ? factorCites(component.subsector, c) : c.rate.length ? [] : inputCites(component);
  const line = (
    <>
      <span>
        <Named name={label || gas} cites={cites} />
      </span>
      <span className="count">
        {heatOf(c) ? (
          <>
            <i>×</i> {exact(c.factor!.value * 1000)} {t("кг/ТДж", "kg/TJ")}
          </>
        ) : (
          <>
            {label && <small>{gas}</small>} {isWarming(c) && perOne(each / c.gwp100!, unit)}
          </>
        )}
      </span>
      <span className="each">
        {isWarming(c) && (
          <>
            <i>×</i> {whole(c.gwp100!)}
          </>
        )}
      </span>
      <span className="sum">
        <i>=</i> <b>{perOne(each, unit)}</b>
      </span>
    </>
  );
  const className = isSmall ? "gas small" : "gas";
  if (!c.rate.length) return <div className={className}>{line}</div>;
  return (
    <details>
      <summary className={className}>
        {line}
        <ChevronDown size={16} aria-hidden className="chevron" />
      </summary>
      <Terms terms={stepTerms(item, c.rate, year)} />
    </details>
  );
}

type Term = { op?: Step["op"]; name: string; note?: string; value: string; unit?: string; cites: Origin[] };
const SIGNS = { x: "×", "/": "÷", "+": "+", "-": "−", min: "≤" };

/** A year is named when it is not the year on the page. Uptake is shown without its minus, like its result. */
const stepTerms = ({ component, calculation }: Item, steps: Step[], year: number): Term[] =>
  steps.map((s, i) => ({
    op: i > 0 ? s.op : undefined,
    name: stepName(s.name),
    note: s.year === year ? undefined : t(`за ${s.year} год`, `for ${s.year}`),
    value: exact(s.name === "carbon_to_co2" && calculation.tco2e < 0 ? Math.abs(s.value) : s.value),
    unit: unitName(s.unit),
    cites: stepCites(s, component.subsector),
  }));

/** The steps go from left to right, so a sum that is then multiplied needs brackets around all before it. */
const closesBefore = (terms: Term[]) => {
  let isSum = false;
  return terms.map(({ op }) => {
    const closes = isSum && (op === "x" || op === "/");
    isSum = op === "+" || op === "-" || op === "min" || (isSum && !closes);
    return closes;
  });
};

/** One equation: each number stands over its name and source. */
function Terms({ terms }: { terms: Term[] }) {
  const closes = closesBefore(terms);
  return (
    <dl className="terms">
      {terms.map(({ op, name, note, value, unit, cites }, i) => (
        <div key={i}>
          <dt>
            <Named name={name} cites={cites} />
            {note && <small>{note}</small>}
          </dt>
          <dd>
            {op && <i>{SIGNS[op]} </i>}
            {i === 0 && "(".repeat(closes.filter(Boolean).length)}
            <b>{value}</b>
            {unit && ` ${unit}`}
            {closes[i + 1] && ")"}
          </dd>
        </div>
      ))}
    </dl>
  );
}

const Row = ({ name, children }: { name: string; children: ReactNode }) => (
  <section className="working">
    <h3>{name}</h3>
    {children}
  </section>
);
