import { ChevronDown } from "lucide-react";
import type { ReactNode } from "react";
import type { Calculation, Component, Step } from "./api";
import { Cite } from "./Cite";
import { exact, exactPercent, mass, whole } from "./format";
import { type Cite as Origin, factorCites, inputCites, kilograms, shareCites, stepCites, warmingCite } from "./sources";
import { componentName, gasName, inputName, perUnit, plantName, sharedBy, stepName, unitName } from "./words";

type Props = { component: Component; year: number; group: string; isOpen: boolean };

/** The working behind one figure: how much there is here, then what each gas adds. One of a group is open at a time. */
export function Formula({ component, year, group, isOpen }: Props) {
  const byPlant = [...Map.groupBy(component.calculations.filter((c) => c.tco2e !== 0), (c) => c.plant)];
  return (
    <details className="formula" name={group} open={isOpen}>
      <summary><span className="name">{componentName(component.subsector)}</span> <b>{mass(Math.abs(component.tco2e))}</b> <ChevronDown size={16} aria-hidden className="chevron" /></summary>
      {byPlant.map(([plant, calculations]) => (
        <section key={plant}>
          {plant && <h3>{plantName(plant)}</h3>}
          <Working component={component} calculations={calculations} year={year} />
        </section>
      ))}
    </details>
  );
}

function Working({ component, calculations, year }: { component: Component; calculations: Calculation[]; year: number }) {
  const { subsector } = component;
  const [first] = calculations;
  const byFactor = calculations.filter((c) => c.factor);
  if (!byFactor.length && !first!.rate.length) {
    return <dl className="ledger"><Line name="Завод сообщил в опросе" cites={inputCites(component)}><b>{mass(first!.tco2e)}</b> CO₂</Line></dl>;
  }
  return (
    <>
      <Quantity calculation={first!} component={component} year={year} />
      {byFactor.length > 0 && <Gases calculations={byFactor} subsector={subsector} />}
      {calculations.filter((c) => c.rate.length).map((c) => (
        <dl key={c.gas} className="ledger">
          <Steps steps={c.rate} subsector={subsector} year={year} continues />
          {isStronger(c) && c.gas !== "CO2e" && !c.rate.some((s) => s.unit === "t CO2e") && <Line name={`${gasName(c.gas)} сильнее CO₂`} cites={[warmingCite(c.gas, c.gwp100!)]}>× <b>{whole(c.gwp100!)}</b></Line>}
          <Line name={c.gas === "CO2" ? "CO₂" : `${gasName(c.gas)} в пересчёте на CO₂`} isResult>= <b>{mass(c.tco2e)}</b></Line>
        </dl>
      ))}
    </>
  );
}

const isStronger = ({ gwp100 }: Calculation) => (gwp100 ?? 1) > 1;

/** The counted quantity: the region's, this district's share of it, and what that makes. */
function Quantity({ calculation, component: { subsector, ...component }, year }: { calculation: Calculation; component: Component; year: number }) {
  const { activity_value: here, activity_unit, region_activity: region, shared_by, quantity, plant } = calculation;
  if (!here || !activity_unit) return null;
  const amount = (v: number) => <><b>{exact(v)}</b> {inputName(subsector, activity_unit)}</>;
  const isShared = region && shared_by && here < region * 0.9999;
  // Forest is worked out in carbon, straight from the steps.
  const total = subsector === "forest" ? null : amount(isShared ? region : here);
  const place = plant ? "За год" : isShared || shared_by ? "В области" : "Здесь";
  return (
    <dl className="ledger">
      <Steps steps={quantity} subsector={subsector} year={year} />
      {total && quantity.length !== 1 && <Line name={place} cites={quantity.length ? [] : inputCites({ subsector, ...component })} isResult={quantity.length > 0}>{quantity.length > 0 && "= "}{total}</Line>}
      {isShared && (
        <>
          <Line name="Доля района" note={sharedBy(shared_by)} cites={shareCites(shared_by)}>× <b>{exactPercent(here / region)}</b></Line>
          <Line name="В районе" isResult>= {amount(here)}</Line>
        </>
      )}
    </dl>
  );
}

const SIGNS = { x: "×", "/": "÷", "+": "+", "-": "−", min: "≤" };

/** Every number on its own line. A year is named when it is not the year on the page. */
const Steps = ({ steps, subsector, year, continues }: { steps: Step[]; subsector: string; year: number; continues?: boolean }) =>
  steps.map((s, i) => (
    <Line key={i} name={stepName(s.name)} note={s.year === year ? undefined : `за ${s.year} год`} cites={stepCites(s, subsector)}>
      {(i > 0 || continues) && SIGNS[s.op]} <b>{exact(s.value)}</b> {unitName(s.unit)}
    </Line>
  ));

type LineProps = { name: string; note?: string; cites?: Origin[]; isResult?: boolean; children: ReactNode };
const Line = ({ name, note, cites = [], isResult, children }: LineProps) => (
  <div className={isResult ? "result" : undefined}>
    <dt>{name}<Cite cites={cites} />{note && <small>{note}</small>}</dt>
    <dd>{children}</dd>
  </div>
);

function Gases({ calculations, subsector }: { calculations: Calculation[]; subsector: string }) {
  return (
    <table>
      <thead><tr><th scope="col">Газ</th><th scope="col">{perUnit(subsector, calculations[0]!.factor!.unit)}</th><th scope="col">сильнее CO₂</th><th scope="col">CO₂-экв.</th></tr></thead>
      <tbody>
        {calculations.map((c) => (
          <tr key={c.gas}>
            <th scope="row">{gasName(c.gas)}<Cite cites={[...factorCites(subsector, c), ...(isStronger(c) ? [warmingCite(c.gas, c.gwp100!)] : [])]} /></th>
            <td>{kilograms(c.factor!.value)}</td>
            <td>{isStronger(c) && <>× {whole(c.gwp100!)}</>}</td>
            <td><b>{mass(c.tco2e)}</b></td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
