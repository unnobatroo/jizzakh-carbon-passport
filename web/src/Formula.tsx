import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";
import type { Calculation, Step } from "./api";
import { Cite } from "./Cite";
import { exact, exactPercent, mass, whole } from "./format";
import { amountOf, type Group, heatOf, inSoldUnits, type Item, perOne, unitOf, withoutHeat } from "./groups";
import { type Cite as Origin, factorCites, inputCites, shareCites, stepCites, warmingCite } from "./sources";
import { gasName, sharedBy, stepName, unitName } from "./words";

/** One row of a part: an equation that reads left to right, and opens to where its two numbers come from. */
export function Formula({ group, exclusive, year }: { group: Group; exclusive: string; year: number }) {
  const { name, items, amount, unit, tco2e } = group;
  const [figure, counted] = amountOf(amount, unit);
  return (
    <details className="formula" name={exclusive}>
      <summary>
        <span className="name">{name}</span>
        <span className="count">{figure} <small>{counted}</small></span>
        <span className="each"><i>×</i> {perOne(tco2e / amount, unit)}<small>{unitOf(unit).per}</small></span>
        <span className="sum"><i>=</i> <b>{mass(Math.abs(tco2e))}</b></span>
        <ChevronDown size={16} aria-hidden className="chevron" />
      </summary>
      <div className="origins">
        {items[0]!.component.subsector === "forest" ? <Origins title="Как получилось"><Steps {...items[0]!} steps={[...items[0]!.calculation.quantity, ...items[0]!.calculation.rate]} year={year} /></Origins> : <><Count group={group} year={year} /><Each group={group} year={year} /></>}
      </div>
    </details>
  );
}

const Origins = ({ title, children }: { title: string; children: ReactNode }) => <section><h3>{title}</h3><dl className="ledger">{children}</dl></section>;

/** Where the count comes from: a regional figure, and this district's share of it. */
function Count({ group: { items, amount, unit }, year }: { group: Group; year: number }) {
  const { component, calculation } = items[0]!;
  const { region_activity, shared_by } = calculation;
  const region = region_activity === null ? null : inSoldUnits(calculation, region_activity);
  const isShared = region !== null && shared_by !== null && amount < region * 0.9999;
  const steps = withoutHeat(calculation);
  const show = (v: number) => { const [figure, of] = amountOf(v, unit); return <><b>{figure}</b> {of}</>; };
  return (
    <Origins title={`Откуда ${amountOf(amount, unit).join(" ")}`}>
      <Steps component={component} steps={steps} year={year} />
      {steps.length !== 1 && <Line name={isShared || shared_by ? "В области" : "За год"} cites={steps.length ? [] : inputCites(component)} isResult={steps.length > 0}>{steps.length > 0 && "= "}{show(isShared ? region : amount)}</Line>}
      {isShared && <Line name="Доля района" note={sharedBy(shared_by)} cites={shareCites(shared_by)}>× <b>{exactPercent(amount / region)}</b></Line>}
      {isShared && <Line name="В районе" isResult>= {show(amount)}</Line>}
    </Origins>
  );
}

/** What one unit gives: a line for each process and gas, adding up to the figure in the equation. */
function Each({ group: { items, amount, unit, tco2e }, year }: { group: Group; year: number }) {
  const { one } = unitOf(unit);
  const [only] = items;
  if (items.length === 1 && only!.calculation.rate.length) {
    return (
      <Origins title={`Сколько на ${one}`}>
        <Steps {...only!} steps={only!.calculation.rate} year={year} />
        <Warming {...only!} />
        <Line name="На единицу" isResult>= <b>{perOne(tco2e / amount, unit)}</b> CO₂-экв.</Line>
      </Origins>
    );
  }
  const largest = [...items].sort((a, b) => Math.abs(b.calculation.tco2e) - Math.abs(a.calculation.tco2e));
  return (
    <section>
      <h3>Сколько на {one}</h3>
      <div className="gases">
        {largest.map((item) => <Gas key={item.component.subsector + item.calculation.gas} item={item} amount={amount} unit={unit} isSmall={item.calculation.tco2e < tco2e * 0.01} year={year} />)}
        <p className="gas total"><span>Всего</span><b>{perOne(tco2e / amount, unit)}</b></p>
      </div>
    </section>
  );
}

const isStronger = ({ gwp100 }: Calculation) => (gwp100 ?? 1) > 1;

function Gas({ item, amount, unit, isSmall, year }: { item: Item; amount: number; unit: string; isSmall: boolean; year: number }) {
  const { component, calculation: c, label } = item;
  const heat = heatOf(c);
  const steps = heat ? [heat] : c.rate;
  const cites = c.factor ? factorCites(component.subsector, c) : steps.length ? [] : inputCites(component);
  const isWarming = isStronger(c) && c.gas !== "CO2e";
  const line = (
    <>
      <span><Named name={label || gasName(c.gas)} cites={steps.length ? [] : cites} />{steps.length > 0 && <ChevronDown size={14} aria-hidden className="chevron" />}</span>
      <b>{perOne(c.tco2e / amount, unit)}</b>
      {(label || isWarming) && <small>{label && gasName(c.gas)} {isWarming && `${perOne(c.tco2e / c.gwp100! / amount, unit)} × ${whole(c.gwp100!)}`}</small>}
    </>
  );
  const className = isSmall ? "gas small" : "gas";
  if (!steps.length) return <p className={className}>{line}</p>;
  return (
    <details>
      <summary className={className}>{line}</summary>
      <dl className="ledger">
        <Steps component={component} steps={steps} year={year} />
        {c.factor && <Line name={`${gasName(c.gas)} на единицу тепла`} cites={cites}>× <b>{exact(c.factor.value * 1000)}</b> кг/ТДж</Line>}
        <Warming calculation={c} />
      </dl>
    </details>
  );
}

const Warming = ({ calculation: c }: Pick<Item, "calculation">) =>
  isStronger(c) && c.gas !== "CO2e" && !c.rate.some((s) => s.unit === "t CO2e") && <Line name={`${gasName(c.gas)} сильнее CO₂`} cites={[warmingCite(c.gas, c.gwp100!)]}>× <b>{whole(c.gwp100!)}</b></Line>;

const SIGNS = { x: "×", "/": "÷", "+": "+", "-": "−", min: "≤" };

/** Every number on its own line. A year is named when it is not the year on the page. */
const Steps = ({ steps, component, year }: Pick<Item, "component"> & { steps: Step[]; year: number }) =>
  steps.map((s, i) => (
    <Line key={i} name={stepName(s.name)} note={s.year === year ? undefined : `за ${s.year} год`} cites={stepCites(s, component.subsector)}>
      {i > 0 && SIGNS[s.op]} <b>{exact(s.value)}</b> {unitName(s.unit)}
    </Line>
  ));

/** Keeps the source number on the line of the last word. */
const Named = ({ name, cites }: { name: string; cites: Origin[] }) => {
  const last = name.lastIndexOf(" ") + 1;
  return <>{name.slice(0, last)}<span className="keep">{name.slice(last)}<Cite cites={cites} /></span></>;
};

type LineProps = { name: string; note?: string; cites?: Origin[]; isResult?: boolean; children: ReactNode };
const Line = ({ name, note, cites = [], isResult, children }: LineProps) => (
  <div className={isResult ? "result" : undefined}>
    <dt><Named name={name} cites={cites} />{note && <small>{note}</small>}</dt>
    <dd>{children}</dd>
  </div>
);
