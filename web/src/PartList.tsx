import { ChevronDown } from "lucide-react";
import type { Component, Slice } from "./api";
import { Formula } from "./Formula";
import { mass, percent } from "./format";
import { groupsOf } from "./groups";
import { PARTS, partOf } from "./parts";

type Props = { parts: Slice[]; components: Component[]; year: number; onToggle?: (part: string, isOpen: boolean) => void };

/** Parts of one figure, the largest first. Each opens to its calculations. */
export function PartList({ parts, components, year, onToggle }: Props) {
  const whole = parts.reduce((sum, p) => sum + Math.abs(p.tco2e), 0);
  return (
    <div className="parts">
      {parts.map(({ scope, part, tco2e }) => {
        const { name, about, icon: Icon, ink } = PARTS[part]!;
        return (
          <details key={part} className="part" name={scope} onToggle={(e) => e.target === e.currentTarget && onToggle?.(part, e.currentTarget.open)}>
            <summary>
              <Icon size={18} color={ink} aria-hidden />
              <span className="name">{name} <small>{scope === "scope_2" && part === "cement" ? "мельницы и печи заводов" : about}</small></span>
              <b>{mass(Math.abs(tco2e))}</b>
              <span className="share">{percent(Math.abs(tco2e) / whole)}</span>
              <ChevronDown size={16} aria-hidden className="chevron" />
            </summary>
            <div className="formulas">
              <p className="heads" aria-hidden="true"><span>Что считаем</span><span>Сколько</span><span>На единицу</span><span>CO₂-экв.</span></p>
              {groupsOf(components.filter((c) => c.scope === scope && partOf(c) === part)).map((g) => <Formula key={g.name} group={g} exclusive={`${scope} ${part}`} year={year} />)}
            </div>
          </details>
        );
      })}
    </div>
  );
}

/** What a figure is made of, as one bar. */
export const Mix = ({ parts, colour }: { parts: Slice[]; colour?: string }) => (
  <span className="mix" aria-hidden="true">{parts.map(({ part, tco2e }) => <i key={part} style={{ flexGrow: Math.abs(tco2e), background: colour ?? PARTS[part]!.colour }} />)}</span>
);
