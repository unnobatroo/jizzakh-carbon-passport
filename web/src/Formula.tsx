import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";
import type { Calculation, Step } from "./api";
import { Named } from "./Cite";
import { exact, exactPercent, mass, whole } from "./format";
import { amountOf, type Group, heatOf, inSoldUnits, type Item, perOne, unitOf, withoutHeat } from "./groups";
import { type Cite as Origin, countCites, factorCites, inputCites, shareCites, stepCites, warmingCite } from "./sources";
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
        <span className="sum"><i>=</i> <b>{mass(Math.abs(group.tco2e))}</b></span>
        <ChevronDown size={16} aria-hidden className="chevron" />
      </summary>
      <Origins group={group} year={year} />
    </details>
  );
}

/** The only row of a part. The part has already given its name and its result. */
export const OnlyFormula = ({ group, year }: Props) => (
  <div className="formula">
    <p className="equation"><Factors {...group} /></p>
    <Origins group={group} year={year} />
  </div>
);

function Factors({ amount, unit, tco2e }: Group) {
  const [figure, counted] = amountOf(amount, unit);
  return (
    <>
      <span className="count">{figure} <small>{counted}</small></span>
      <span className="each"><i>×</i> {perOne(tco2e / amount, unit)}<small>{unitOf(unit).per}</small></span>
    </>
  );
}

function Origins({ group, year }: Props) {
  const [first] = group.items;
  if (first!.component.subsector === "forest") return <div className="origins"><dl className="ledger"><Steps {...first!} steps={[...first!.calculation.quantity, ...first!.calculation.rate]} year={year} /></dl></div>;
  return <div className="origins"><Count group={group} year={year} /><Each group={group} year={year} /></div>;
}

/** Where the count comes from: a regional figure, and this district's share of it. A count taken as it stands needs only its source. */
function Count({ group: { items, amount, unit }, year }: Props) {
  const { component, calculation } = items[0]!;
  const { region_activity, shared_by } = calculation;
  const region = region_activity === null ? null : inSoldUnits(calculation, region_activity);
  const isShared = region !== null && shared_by !== null && amount < region * 0.9999;
  const steps = withoutHeat(calculation);
  const cites = steps.length ? steps.flatMap((s) => stepCites(s, component.subsector)) : countCites(component);
  if (!isShared && steps.length < 2) return <h3 className="single"><Named name={t("Количество", "Amount")} cites={cites} /></h3>;
  const [figure, counted] = amountOf(region ?? 0, unit);
  return (
    <section>
      <h3>{t("Количество", "Amount")}</h3>
      <dl className="ledger">
        {steps.length > 1 && <Steps component={component} steps={steps} year={year} />}
        {isShared && <Line name={t("В области", "In the region")} cites={steps.length > 1 ? [] : cites} isResult={steps.length > 1}>{steps.length > 1 && "= "}<b>{figure}</b> {counted}</Line>}
        {isShared && <Line name={t("Доля района", "District’s share")} note={sharedBy(shared_by)} cites={shareCites(shared_by)}>× <b>{exactPercent(amount / region)}</b></Line>}
      </dl>
    </section>
  );
}

/** What one unit gives: a line for each process and gas, adding up to the figure in the equation. */
function Each({ group: { items, amount, unit, tco2e }, year }: Props) {
  const [only] = items;
  const isSteps = items.length === 1 && only!.calculation.rate.length > 0;
  const largest = [...items].sort((a, b) => Math.abs(b.calculation.tco2e) - Math.abs(a.calculation.tco2e));
  return (
    <section>
      <h3>{t("На", "Per")} {unitOf(unit).one}</h3>
      {isSteps
        ? <dl className="ledger"><Steps {...only!} steps={only!.calculation.rate} year={year} /><Warming {...only!} /></dl>
        : <div className="gases">{largest.map((item) => <Gas key={item.component.subsector + item.calculation.gas} item={item} amount={amount} unit={unit} isSmall={item.calculation.tco2e < tco2e * 0.01} year={year} />)}</div>}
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
      <span><Named name={label || gasName(c.gas)} cites={steps.length ? [] : cites} />{steps.length > 0 && <ChevronDown size={16} aria-hidden className="chevron" />}</span>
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
        {c.factor && <Line name={`${gasName(c.gas)} ${t("на ТДж", "per TJ")}`} cites={cites}>× <b>{exact(c.factor.value * 1000)}</b> {t("кг", "kg")}</Line>}
        <Warming calculation={c} />
      </dl>
    </details>
  );
}

const Warming = ({ calculation: c }: Pick<Item, "calculation">) =>
  isStronger(c) && c.gas !== "CO2e" && !c.rate.some((s) => s.unit === "t CO2e") && <Line name={`${t("ПГП", "GWP")} ${gasName(c.gas)}`} cites={[warmingCite(c.gas, c.gwp100!)]}>× <b>{whole(c.gwp100!)}</b></Line>;

const SIGNS = { x: "×", "/": "÷", "+": "+", "-": "−", min: "≤" };

/** Every number on its own line. A year is named when it is not the year on the page. Uptake is shown without its minus, like its result. */
const Steps = ({ steps, component, year }: Pick<Item, "component"> & { steps: Step[]; year: number }) =>
  steps.map((s, i) => (
    <Line key={i} name={stepName(s.name)} note={s.year === year ? undefined : t(`за ${s.year} год`, `for ${s.year}`)} cites={stepCites(s, component.subsector)}>
      {i > 0 && SIGNS[s.op]} <b>{exact(s.name === "carbon_to_co2" ? Math.abs(s.value) : s.value)}</b> {unitName(s.unit)}
    </Line>
  ));

type LineProps = { name: string; note?: string; cites?: Origin[]; isResult?: boolean; children: ReactNode };
const Line = ({ name, note, cites = [], isResult, children }: LineProps) => (
  <div className={isResult ? "result" : undefined}>
    <dt><Named name={name} cites={cites} />{note && <small>{note}</small>}</dt>
    <dd>{children}</dd>
  </div>
);
