import type { Area, Scope } from "./api";
import { mass } from "./format";
import type { Ground } from "./grounds";
import { biggestFirst, PARTS } from "./parts";
import { Mix } from "./PartList";
import { Swatch } from "./Swatch";

/** What the colours of a map mean, and whose map it is. */
export const GroundKey = ({ icon: Icon, title, source, legend }: Ground) => (
  <>
    <b>
      <span>
        <Icon size={16} aria-hidden /> {title}
      </span>
    </b>
    <ul className="key">
      {legend.map(([icon, colour, name]) => (
        <li key={name}>
          <Swatch {...{ icon, colour }} />
          {name}
        </li>
      ))}
    </ul>
    <small className="from">{source}</small>
  </>
);

/** What the figure of the district under the pointer is made of, without opening it. Uptake is positive here, as in the caption. */
export function Parts({ of, year, scope }: { of: Area; year: number; scope: Scope }) {
  const parts = biggestFirst(of.years.find((y) => y.year === year)!, scope);
  return (
    <>
      {parts.every((p) => p.tco2e < 0 === parts[0]!.tco2e < 0) && <Mix parts={parts} />}
      <ul>
        {parts.map(({ part, tco2e }) => {
          const { icon: Icon, ink, name } = PARTS[part]!;
          return (
            <li key={part}>
              <Icon size={14} color={ink} aria-hidden /> {name} <b>{mass(scope === "lulucf" ? -tco2e : tco2e)}</b>
            </li>
          );
        })}
      </ul>
    </>
  );
}
