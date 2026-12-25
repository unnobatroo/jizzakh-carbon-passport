import type { ReactNode } from "react";
import type { Calculation, Component } from "./api";
import { Cite } from "./Cite";
import { mass, percent, whole } from "./format";
import { type Cite as Origin, factorCites, inputCites, kilograms, shareCites, warmingCite } from "./sources";
import { componentName, factorUnit, gasName, inputName, sharedBy, stepsOf } from "./words";

type Props = { component: Component; year: number };

/** The working behind one figure, written as the multiplication it is. Every term carries its source. */
export function Formula({ component, year }: Props) {
  const { subsector, calculations, tco2e } = component;
  const [exact, inSteps] = [calculations.filter((c) => c.factor), calculations.filter((c) => !c.factor)];
  return (
    <article className="formula">
      <h4>{componentName(subsector)} <b>{mass(tco2e)}</b></h4>
      {exact.map((c) => <Multiplication key={c.gas} calculation={c} component={component} />)}
      {inSteps.length > 0 && (
        <p>{stepsOf(subsector, year)} <Cite cites={[...inputCites(component), ...inSteps.flatMap((c) => factorCites(subsector, c)), ...inSteps.filter((c) => c.gwp100 && c.gwp100 > 1).map((c) => warmingCite(c.gas, c.gwp100!))]} /></p>
      )}
      {inSteps[0]?.shared_by && isShare(inSteps[0]) && <p>На район приходится {percent(inSteps[0].activity_value! / inSteps[0].region_activity!)}: доля считается {sharedBy(inSteps[0].shared_by)}. <Cite cites={shareCites(inSteps[0].shared_by)} /></p>}
    </article>
  );
}

const isShare = ({ activity_value: input, region_activity: region }: Calculation) => input !== null && region !== null && input < region * 0.9999;

function Multiplication({ calculation, component }: { calculation: Calculation; component: Component }) {
  const { subsector } = component;
  const { activity_value: input, activity_unit, region_activity: region, shared_by, factor, gas, gwp100, tco2e } = calculation;
  if (!factor || !input) return null;
  const shared = isShare(calculation) && region !== null && shared_by;
  return (
    <div className="terms">
      <Term value={whole(shared ? region : input)} cites={inputCites(component)}>{inputName(subsector, activity_unit ?? "")}{shared && " в области"}</Term>
      {shared && <Term sign="×" value={percent(input / region)} cites={shareCites(shared_by)}>доля района {sharedBy(shared_by)}</Term>}
      <Term sign="×" value={kilograms(factor.value)} cites={factorCites(subsector, calculation)}>{factorUnit(subsector, factor.unit, gas)}</Term>
      {gwp100 !== null && gwp100 > 1 && <Term sign="×" value={whole(gwp100)} cites={[warmingCite(gas, gwp100)]}>{gasName(gas)} в пересчёте на CO₂</Term>}
      <Term sign="=" value={mass(tco2e)}>CO₂-экв.</Term>
    </div>
  );
}

const Term = ({ sign, value, cites = [], children }: { sign?: "×" | "="; value: string; cites?: Origin[]; children: ReactNode }) => (
  <span className="term">{sign && <i>{sign}</i>}<span><b>{value}</b><Cite cites={cites} /><small>{children}</small></span></span>
);
