import { type Area, type Scope, yearOf } from "./api";
import { mass, shortName } from "./format";
import type { Ground } from "./grounds";
import { t } from "./lang";
import { Mix } from "./PartList";
import { biggestFirst, type Metric, PARTS } from "./parts";
import { Swatch } from "./Swatch";

/** How strongly a district is coloured. The power keeps small districts apart beside one very large one. */
export const tint = (share: number) => 0.8 * share ** 0.7;

/** The figures that have parts, by the metric's key. The others are parts themselves. */
const COMPOSED: Record<string, Scope> = {
  total: "scope_1",
  person: "scope_1",
  electricity: "scope_2",
  trees: "lulucf",
};

type Props = {
  area: Area;
  year: number;
  metric: Metric;
  ground?: Ground;
  strength: number;
  /** The figure that the darkest colour stands for. */
  largest: number;
  isHovered: boolean;
  isRegion: boolean;
};

/** The card over the map: what the map shows, and the figure of the area under the pointer or of the chosen one. */
export function Caption({ area, year, metric, ground, strength, largest, isHovered, isRegion }: Props) {
  const scope = COMPOSED[metric.key];
  return (
    <div className="shown" aria-live="polite">
      {ground ? (
        <GroundKey {...ground} />
      ) : (
        <>
          <span>
            <metric.icon size={16} aria-hidden /> {metric.title}, {year}
          </span>
          <b>
            {shortName(area.unit)} <em>{metric.label(metric.value(yearOf(area, year)))}</em>
          </b>
          {isRegion && !isHovered && <Scale {...{ metric, strength, largest }} />}
          {isHovered && scope && <Parts of={area} year={year} scope={scope} />}
        </>
      )}
    </div>
  );
}

/** From the lightest colour of the map to the darkest, and the sign for a place without a figure. */
function Scale({ metric, strength, largest }: Pick<Props, "metric" | "strength" | "largest">) {
  const stops = [0, 0.1, 0.4, 1].map(
    (share) => `color-mix(in srgb, ${metric.colour} ${100 * strength * tint(share)}%, #b5a99a) ${100 * share}%`,
  );
  return (
    <>
      <small>
        0 <i style={{ background: `linear-gradient(to right, ${stops.join(",")})` }} /> {metric.label(largest)}
      </small>
      <small>
        <i className="ring" /> {t("место без оценки выбросов", "place without an estimate")}
      </small>
    </>
  );
}

/** What the colours of a map mean, and whose map it is. */
const GroundKey = ({ icon: Icon, title, source, legend }: Ground) => (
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
function Parts({ of, year, scope }: { of: Area; year: number; scope: Scope }) {
  const parts = biggestFirst(yearOf(of, year), scope);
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
