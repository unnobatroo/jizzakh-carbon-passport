import { ChevronDown } from "lucide-react";
import type { Component, Slice } from "./api";
import { Formula, OnlyFormula } from "./Formula";
import { mass, percent } from "./format";
import { groupsOf } from "./groups";
import { PARTS, partOf } from "./parts";

type Props = { parts: Slice[]; components: Component[]; year: number; onToggle?: (part: string, isOpen: boolean) => void; onPoint?: (part: string) => void };

/** Parts of one figure, the largest first. Each opens to its calculations. */
export function PartList({ parts, components, year, onToggle, onPoint }: Props) {
  const whole = parts.reduce((sum, p) => sum + Math.abs(p.tco2e), 0);
  return (
    <div className="parts">
      {parts.map(({ scope, part, tco2e }) => {
        const { name, icon: Icon, ink } = PARTS[part]!;
        const groups = groupsOf(components.filter((c) => c.scope === scope && partOf(c) === part));
        return (
          <details key={part} className="part" name={scope} onPointerEnter={() => onPoint?.(part)} onPointerLeave={() => onPoint?.("")} onToggle={(e) => e.target === e.currentTarget && onToggle?.(part, e.currentTarget.open)}>
            <summary>
              <Icon size={16} color={ink} aria-hidden />
              <span className="name">{name}</span>
              <b>{mass(Math.abs(tco2e))}</b>
              <span className="share">{percent(Math.abs(tco2e) / whole)}</span>
              <ChevronDown size={16} aria-hidden className="chevron" />
            </summary>
            <div className="formulas">
              {groups.length === 1 ? <OnlyFormula group={groups[0]!} year={year} /> : groups.map((g) => <Formula key={g.name} group={g} exclusive={`${scope} ${part}`} year={year} />)}
            </div>
          </details>
        );
      })}
    </div>
  );
}

/** What a figure is made of, as one bar. With one part lit, the rest go quiet. */
export const Mix = ({ parts, colour, lit }: { parts: Slice[]; colour?: string; lit?: string }) => (
  <span className="mix" aria-hidden="true">{parts.map(({ part, tco2e }) => <i key={part} data-quiet={isQuiet(parts, part, lit)} style={{ flexGrow: Math.abs(tco2e), background: colour ?? PARTS[part]!.colour }} />)}</span>
);

/** Whether another part of the same bar is the one to look at. */
export const isQuiet = (parts: Slice[], part: string, lit?: string) => (part !== lit && parts.some((p) => p.part === lit)) || undefined;
