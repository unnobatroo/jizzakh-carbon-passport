import { ChevronDown } from "lucide-react";
import type { CSSProperties } from "react";
import type { Component, Slice } from "./api";
import { Formula, OnlyFormula } from "./Formula";
import { change, mass, percent } from "./format";
import { groupsOf } from "./groups";
import { PARTS, partOf } from "./parts";

type Props = {
  parts: Slice[];
  components: Component[];
  year: number;
  onToggle?: (part: string, isOpen: boolean) => void;
};

/** Parts of one figure, the largest first. Each opens to its calculations. */
export function PartList({ parts, components, year, onToggle }: Props) {
  const isMixed = parts.some((p) => p.tco2e > 0) && parts.some((p) => p.tco2e < 0); // orchards cleared while the forest grows: no shares of a whole
  const whole = parts.reduce((sum, p) => sum + Math.abs(p.tco2e), 0);
  return (
    <div className="parts">
      {parts.map(({ scope, part, tco2e }) => {
        const { name, icon: Icon, ink } = PARTS[part]!;
        const groups = groupsOf(components.filter((c) => c.scope === scope && partOf(c) === part));
        return (
          <details
            key={part}
            className="part"
            name={scope}
            onToggle={(e) => e.target === e.currentTarget && onToggle?.(part, e.currentTarget.open)}
          >
            <summary>
              <Icon size={16} color={ink} aria-hidden />
              <span className="name">{name}</span>
              <b>{scope === "lulucf" && tco2e > 0 ? change(tco2e) : isMixed ? mass(tco2e) : mass(Math.abs(tco2e))}</b>
              <span className="share">{!isMixed && percent(Math.abs(tco2e) / whole)}</span>
              <ChevronDown size={16} aria-hidden className="chevron" />
            </summary>
            <div className="formulas">
              {groups.length === 1 ? (
                <OnlyFormula group={groups[0]!} year={year} />
              ) : (
                groups.map((g) => <Formula key={g.name} group={g} exclusive={`${scope} ${part}`} year={year} />)
              )}
            </div>
          </details>
        );
      })}
    </div>
  );
}

/** What a figure is made of, as one bar. With one part open, the rest go quiet. */
export const Mix = ({ parts, colour, open }: { parts: Slice[]; colour?: string; open?: string }) => (
  <span
    className="mix"
    aria-hidden="true"
    style={{ "--whole": parts.reduce((sum, p) => sum + Math.abs(p.tco2e), 0) } as CSSProperties}
  >
    {parts.map(({ part, tco2e }) => (
      <i
        key={part}
        data-quiet={isQuiet(parts, part, open)}
        style={{ width: `calc(100% * ${Math.abs(tco2e)} / var(--whole))`, background: colour ?? PARTS[part]!.colour }}
      />
    ))}
  </span>
);

/** Whether another part of the same bar is the open one. */
export const isQuiet = (parts: Slice[], part: string, open?: string) =>
  (part !== open && parts.some((p) => p.part === open)) || undefined;
