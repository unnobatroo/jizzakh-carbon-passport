import { ChevronDown, CircleSlash, CopyCheck, Leaf } from "lucide-react";
import type { Area, AreaYear, Component, Passport } from "./api";
import { Calculation } from "./Calculation";
import { number, precise, sentence } from "./format";
import { type Layer, PARTS, partOf, slices } from "./layers";
import { SourceLinks, SourceNames, Tier } from "./Provenance";
import { componentName } from "./sources";
import { Tortoise } from "./Tortoise";
import { usePassport } from "./usePassport";

/** What the chosen figure is made of. Every part opens to its calculation and its sources. */
export function Breakdown({ area, now, layer }: { area: Area; now: AreaYear; layer: Layer }) {
  const { passport, error, isOld, retry } = usePassport(area.unit.code, now.year);
  const parts = slices(now, layer).sort((a, b) => Math.abs(b.tco2e) - Math.abs(a.tco2e));
  const whole = parts.reduce((sum, p) => sum + Math.abs(p.tco2e), 0);
  const of = (scope: string, part: string) => passport?.components.filter((c) => c.scope === scope && partOf(c) === part) ?? [];

  return (
    <div className="breakdown" aria-busy={isOld && !error}>
      <Sum now={now} layer={layer} />
      <h2>What it is made of</h2>
      <div className="bar" aria-hidden="true">
        {parts.map((p) => <i key={p.scope + p.part} style={{ flexGrow: Math.abs(p.tco2e) / whole, background: PARTS[p.part]!.colour }} />)}
      </div>
      {error && <p role="alert" className="problem">The sources did not load. {error}. <button type="button" onClick={retry}>Try again</button></p>}
      {parts.map((p) => {
        const { name, icon: Icon, colour } = PARTS[p.part]!;
        const components = of(p.scope, p.part);
        return (
          <details key={p.scope + p.part} name="part">
            <summary>
              <i className="swatch" style={{ background: colour }} /><Icon size={18} aria-hidden />
              <span>{name}<SourceNames files={components.flatMap((c) => c.files)} /></span>
              <b>{number(p.tco2e / 1000)}</b><ChevronDown size={16} aria-hidden className="chevron" />
            </summary>
            {components.map((c) => <ComponentDetails key={c.subsector} component={c} area={area.unit.name_en} />)}
          </details>
        );
      })}
      {passport && <Gaps passport={passport} />}
      <details className="aside">
        <summary><Leaf size={18} aria-hidden /><span>Greenness</span><small>in no total</small><ChevronDown size={16} aria-hidden className="chevron" /></summary>
        <p>Only an indicator. Most green here is irrigated annual crops, which release after harvest what they took up.</p>
        <dl className="facts">
          <div><dt>Peak greenness (NDVI)</dt><dd>{now.ndvi_p90 === null ? "no images before 2019" : now.ndvi_p90.toFixed(2)}</dd></div>
          <div><dt>Green cover, crops included</dt><dd>{now.vegetation_cover_pct === null ? `no map for ${now.year}` : `${number(now.vegetation_cover_pct)}%`}</dd></div>
          <div><dt>Carbon standing in forest</dt><dd>{now.biomass_stock_tc === null ? `no map for ${now.year}` : `${number(now.biomass_stock_tc / 1000)} kt C`}</dd></div>
        </dl>
      </details>
    </div>
  );
}

/** Two of the figures are sums themselves, so they show how. */
function Sum({ now, layer }: { now: AreaYear; layer: Layer }) {
  const kt = (tonnes: number | null) => number(tonnes === null ? null : tonnes / 1000);
  const { gross_scope1_tco2e: scope1, lulucf_net_flux_tco2e: land, tco2e_per_capita: each } = now;
  if (layer.id === "net") return <p className="sum">Scope 1 <b>{kt(scope1.value)}</b> + land use <b>({kt(land.value)})</b> = <b>{kt(now.net_territorial_tco2e.value)} kt</b></p>;
  if (layer.id === "person" && each && scope1.value)
    return <p className="sum">Scope 1 <b>{kt(scope1.value)} kt</b> ÷ <b>{number(scope1.value / each)}</b> people = <b>{number(each)} t</b> each</p>;
  return null;
}

function ComponentDetails({ component, area }: { component: Component; area: string }) {
  return (
    <article>
      <h3>{componentName(component.subsector)} <Tier tier={component.data_tier} /><b>{number(component.tco2e / 1000)} kt</b></h3>
      {component.tco2e !== 0 && <Calculation component={component} area={area} />}
      <SourceLinks files={component.files} notes={component.sources} />
    </article>
  );
}

function Gaps({ passport: { exclusions, possible_overlaps } }: { passport: Passport }) {
  return (
    <>
      <details className="aside">
        <summary><CircleSlash size={18} aria-hidden /><span>Not counted</span><small>{exclusions.length} known gaps</small><ChevronDown size={16} aria-hidden className="chevron" /></summary>
        <div className="lead"><Tortoise pose="search" /><p>We know these are missing. The totals leave them out.</p></div>
        <ul>
          {exclusions.map((e) => <li key={`${e.subsector}${e.reason}`}><strong>{e.subsector ? componentName(e.subsector) : "District without data"}</strong> {sentence(e.reason)}.</li>)}
        </ul>
      </details>
      {possible_overlaps.map((o) => (
        <details className="aside" key={o.subsector}>
          <summary><CopyCheck size={18} aria-hidden /><span>Maybe counted twice</span><small>up to {precise(Math.round(o.up_to_tco2e / 1000))} kt</small><ChevronDown size={16} aria-hidden className="chevron" /></summary>
          <p>{o.reason}.</p>
        </details>
      ))}
    </>
  );
}
