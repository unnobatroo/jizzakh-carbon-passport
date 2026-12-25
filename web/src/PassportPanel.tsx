import { ArrowLeft, ChevronRight } from "lucide-react";
import { useEffect, useState } from "react";
import { type Area, type Component, type Figure, get, type Layer, LAYERS, number, type Passport, type Plant, range, REGION, SECTORS, sourceName, TIERS } from "./data";
import { Series } from "./Series";

type Props = { area: Area; layer: Layer; year: number; plants: Plant[]; names: Map<string, string>; onSelect: (code: string) => void };

export function PassportPanel({ area, layer, year, plants, names, onSelect }: Props) {
  const { unit } = area;
  const y = area.years.find((x) => x.year === year)!;
  const isRegion = unit.code === REGION;
  const figures = LAYERS.filter((l) => l.id !== "person").map((l) => ({ ...l, value: l.figure(y) }));
  const floor = Math.min(0, ...figures.map((f) => f.value.low ?? 0));
  const ceiling = Math.max(...figures.map((f) => f.value.high ?? 0));
  const person = LAYERS.find((l) => l.id === "person")!.figure(y);

  return (
    <section className="passport" aria-labelledby="area">
      <header>
        {!isRegion && (
          <button type="button" className="quiet" onClick={() => { onSelect(REGION); document.getElementById("area")!.focus(); }}><ArrowLeft size={16} aria-hidden /> Whole region</button>
        )}
        <h2 id="area" tabIndex={-1}>{unit.name_en}</h2>
        <p className="muted">{[unit.name_uz, unit.name_ru].filter(Boolean).join(" · ")}</p>
      </header>

      <table className="figures">
        <caption>{year}, thousand tonnes CO₂e. The grey line in each bar is zero.</caption>
        <thead><tr><th scope="col">Figure</th><th scope="col">Value</th><th scope="col">Likely range</th></tr></thead>
        <tbody>
          {figures.map((f) => (
            <tr key={f.id}>
              <th scope="row">{f.name}<small>{f.hint}</small></th>
              <td className="value">{number(f.value.value)}</td>
              <td className="spread">{range(f.value)}<Interval figure={f.value} floor={floor} ceiling={ceiling} /></td>
            </tr>
          ))}
        </tbody>
      </table>
      <p className="mix">
        <span className="muted small">Share of the three amounts (Scope 1, Scope 2, land use) by data tier</span>
        {([1, 2, 3] as const).filter((t) => y.tier_breakdown_pct[t]).map((t) => <span key={t}><Tier tier={t} /> {number(y.tier_breakdown_pct[t]!)}%</span>)}
        <a href="#sources">What the figures rest on</a>
      </p>

      <h3>{layer.name}, 2015 to 2025 <span className="muted">{layer.unit}</span></h3>
      <Series area={area} layer={layer} plants={plants} year={year} />
      <p className="muted small">The band is the likely range (95%).</p>

      <h3>Per person and per area</h3>
      <dl className="facts">
        <Fact name="Scope 1 / person" value={`${number(person.value)} t CO₂e`} />
        <Fact name="Scope 1 / km²" value={`${number(y.tco2e_per_km2)} t CO₂e`} />
        <Fact name="Land-use uptake against Scope 1" value={`${number(y.removals_share_of_gross_pct)}%`} />
      </dl>
      <h3>Vegetation <span className="muted">not part of any total</span></h3>
      <dl className="facts">
        <Fact name="Green cover, crops included" value={y.vegetation_cover_pct === null ? `no map for ${year}` : `${number(y.vegetation_cover_pct)}%`} />
        <Fact name="Carbon standing in forest" value={y.biomass_stock_tc === null ? `no map for ${year}` : `${number(y.biomass_stock_tc / 1000)} kt C`} />
      </dl>

      <Sources code={unit.code} year={year} tiers={y.tier_breakdown_pct} names={names} />
    </section>
  );
}

function Interval({ figure, floor, ceiling }: { figure: Figure; floor: number; ceiling: number }) {
  if (figure.value === null || figure.low === null || figure.high === null) return null;
  if (figure.high - figure.low < 0.05 * (ceiling - floor)) return null; // too narrow to draw: the numbers say it better
  const at = (v: number) => (100 * (v - floor)) / (ceiling - floor);
  return (
    <svg className="interval" aria-hidden="true" width="100%" height="10">
      <line x1={`${at(0)}%`} x2={`${at(0)}%`} y1="0" y2="10" className="zero" />
      <line x1={`${at(figure.low)}%`} x2={`${at(figure.high)}%`} y1="5" y2="5" className="band" />
      <line x1={`${at(figure.value)}%`} x2={`${at(figure.value)}%`} y1="0" y2="10" className="point" />
    </svg>
  );
}

const Fact = ({ name, value }: { name: string; value: string }) => <div><dt>{name}</dt><dd>{value}</dd></div>;

const Tier = ({ tier }: { tier: 1 | 2 | 3 }) => <span className={`tier t${tier}`} title={TIERS[tier]}>Tier {tier}</span>;

function Sources({ code, year, tiers, names }: { code: string; year: number; tiers: Passport["tier_breakdown_pct"]; names: Map<string, string> }) {
  const path = `/passports/${code}?year=${year}`;
  const [answer, setAnswer] = useState<{ path: string; data?: Passport; error?: string }>();
  const [attempt, setAttempt] = useState(0);
  useEffect(() => {
    let current = true;
    get<Passport>(path).then((data) => current && setAnswer({ path, data }), (e: Error) => current && setAnswer({ path, error: e.message }));
    return () => { current = false; };
  }, [path, attempt]);

  if (answer?.error && answer.path === path)
    return <p role="alert">The sources did not load. {answer.error}. <button type="button" className="quiet" onClick={() => setAttempt(attempt + 1)}>Try again</button></p>;
  if (!answer?.data) return <p className="muted" aria-live="polite">Loading the sources…</p>;
  const { components, exclusions, possible_overlaps } = answer.data;
  const scope1 = components.filter((c) => c.scope === "scope_1");
  const groups = [
    ...Object.entries(SECTORS).map(([id, name]) => ({ name, rows: scope1.filter((c) => c.gpc_sector === id) })),
    { name: "Scope 2, electricity", rows: components.filter((c) => c.scope === "scope_2") },
    { name: "Land use", rows: components.filter((c) => c.scope === "lulucf") },
  ].filter((g) => g.rows.length > 0);

  return (
    <div aria-busy={answer.path !== path}>
      <h3 id="sources">Where the figures come from</h3>
      <p className="muted small">Shares of Scope 1, Scope 2 and land use, each counted by size.</p>
      <div className="tiers">
        {([1, 2, 3] as const).map((t) => <p key={t}><Tier tier={t} /> <span>{TIERS[t]}</span> <b>{number(tiers[t] ?? 0)}%</b></p>)}
      </div>
      <div className="groups">
        {groups.map((g) => <Group key={g.name} {...g} />)}
      </div>
      <h3>Not counted <span className="muted">{exclusions.length} known gaps</span></h3>
      <p className="muted small">Real emissions are higher wherever one of these exists.</p>
      <ul className="gaps">
        {exclusions.map((e) => (
          <li key={`${e.subsector}${e.reason}`}>
            <strong>{e.subsector ? sourceName(e.subsector) : "District without data"}</strong>
            {code === REGION && e.districts.length < 13 && ` (${e.districts.map((d) => names.get(d)).join(", ")})`}
            <br />{e.reason[0]!.toUpperCase() + e.reason.slice(1)}.
          </li>
        ))}
      </ul>
      {possible_overlaps.length > 0 && <h3>May be counted twice</h3>}
      <ul className="gaps">
        {possible_overlaps.map((o) => <li key={o.subsector}><strong>{sourceName(o.subsector)}, up to {number(o.up_to_tco2e / 1000)} kt CO₂e</strong><br />{o.reason}.</li>)}
      </ul>
    </div>
  );
}

function Group({ name, rows }: { name: string; rows: Component[] }) {
  const lowest = Math.min(...rows.map((r) => r.data_tier)) as 1 | 2 | 3;
  const total = rows.reduce((sum, r) => sum + r.tco2e, 0) / 1000;
  return (
    <details>
      <summary><ChevronRight size={16} aria-hidden /><span>{name}</span>{rows.every((r) => r.data_tier === lowest) ? <Tier tier={lowest} /> : <span className="tier">Mixed</span>}<b>{number(total)}</b></summary>
      <ul>
        {rows.map((r) => (
          <li key={r.subsector}>
            <p><span>{sourceName(r.subsector)}</span><Tier tier={r.data_tier} /><b>{number(r.tco2e / 1000)}</b></p>
            <small>{r.sources.join(". ")}</small>
          </li>
        ))}
      </ul>
    </details>
  );
}
