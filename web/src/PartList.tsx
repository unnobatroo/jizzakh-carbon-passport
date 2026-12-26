import { ChevronDown } from "lucide-react";
import type { Component, Slice } from "./api";
import { Formula } from "./Formula";
import { mass, percent } from "./format";
import { PARTS, partOf } from "./parts";

type Props = { parts: Slice[]; components: Component[]; year: number; onToggle?: (part: string, isOpen: boolean) => void };

/** Parts of one figure, the largest first. Each opens to its calculations. */
export function PartList({ parts, components, year, onToggle }: Props) {
  const whole = parts.reduce((sum, p) => sum + Math.abs(p.tco2e), 0);
  return parts.map(({ scope, part, tco2e }) => {
    const { name, about, icon: Icon, colour, isLight } = PARTS[part]!;
    return (
      <details key={part} className="part" name={scope} onToggle={(e) => onToggle?.(part, e.currentTarget.open)}>
        <summary>
          <span className={isLight ? "badge light" : "badge"} style={{ background: colour }}><Icon size={18} aria-hidden /></span>
          <span className="name">{name}<small>{scope === "scope_2" && part === "cement" ? "мельницы и печи заводов" : about}</small></span>
          <span className="amount"><b>{mass(Math.abs(tco2e))}</b><small>{percent(Math.abs(tco2e) / whole)}</small></span>
          <ChevronDown size={18} aria-hidden className="chevron" />
          <span className="bar"><i style={{ width: `${(100 * Math.abs(tco2e)) / whole}%`, background: colour }} /></span>
        </summary>
        <div className="formulas">
          {components.filter((c) => c.scope === scope && partOf(c) === part && c.tco2e !== 0).map((c, i) => <Formula key={c.subsector} component={c} year={year} group={`${scope} ${part}`} isOpen={i === 0} />)}
        </div>
      </details>
    );
  });
}
