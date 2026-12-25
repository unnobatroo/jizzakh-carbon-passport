import type { Component } from "./api";
import { number, precise } from "./format";
import { Info } from "./Info";
import { gasName, unitName } from "./sources";

/** The working behind one figure: the regional input, this area's share of it, then factor and warming effect for each gas. */
export function Calculation({ component, area }: { component: Component; area: string }) {
  const [main] = component.calculations;
  if (!main) return null;
  const { activity_value: input, activity_unit, region_activity: regional, shared_by } = main;
  const unit = unitName(activity_unit ?? "");
  const isShare = input !== null && regional !== null && input < regional * 0.9999;
  return (
    <div className="calculation">
      {input !== null && (
        <dl>
          {isShare && <div><dt>Jizzakh Region</dt><dd>{number(regional)} {unit}</dd></div>}
          {isShare && <div><dt>× share of {area}<Info about="the share"><p>No district figure exists, so the regional one is split by {shared_by}.</p></Info></dt><dd>{number((100 * input) / regional)}%</dd></div>}
          <div><dt>{isShare ? "= input" : "Input"}</dt><dd><b>{number(input)}</b> {unit}</dd></div>
        </dl>
      )}
      <table>
        <thead><tr><th scope="col">Gas</th><th scope="col">× factor, t</th><th scope="col">× warming</th><th scope="col">= t CO₂e</th></tr></thead>
        <tbody>
          {component.calculations.map(({ gas, factor, gwp100, tco2e }) => (
            <tr key={gas}>
              <th scope="row">{gasName(gas)}</th>
              <td>
                {factor ? precise(factor.value) : input ? `≈ ${precise(tco2e / input / (gwp100 ?? 1))}` : "–"}
                <Info about={`the factor for ${gasName(gas)}`}>
                  {factor ? (
                    <><strong>{precise(factor.value)} {unitName(factor.unit)}</strong><p>{factor.source_ref}.</p>{factor.is_placeholder_default && <p>An international default, not measured in Uzbekistan.</p>}</>
                  ) : <p>The source gives a total or takes several steps, so this is the result divided by the input.</p>}
                </Info>
              </td>
              <td>{gwp100 === null ? "included" : precise(gwp100)}</td>
              <td><b>{number(tco2e)}</b></td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
