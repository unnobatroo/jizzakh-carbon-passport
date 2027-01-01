import { Contrast, type LucideIcon, Satellite } from "lucide-react";
import { type Ground, GROUNDS } from "./grounds";
import { t } from "./lang";
import { METRICS } from "./metrics";

type Props = {
  metric: string;
  ground?: Ground;
  strength: number;
  canFade: boolean;
  onMetric: (key: string) => void;
  onGround: (ground?: Ground) => void;
  onStrength: (strength: number) => void;
};
type Choice = { key: string; icon: LucideIcon; title: string };

/** What the map shows, in two choices: the map itself, and the figure that colours the districts on the satellite picture. */
export function Layers({ metric, ground, strength, canFade, onMetric, onGround, onStrength }: Props) {
  const choice = (name: string, { key, icon: Icon, title }: Choice, isChosen: boolean, onChoose: () => void) => (
    <label key={key}>
      <input type="radio" name={name} checked={isChosen} onChange={onChoose} />
      <Icon size={16} aria-hidden />
      <span>{title}</span>
    </label>
  );
  return (
    <div className="panels">
      <fieldset className="layers grounds">
        <legend className="sr-only">{t("Слой карты", "Map layer")}</legend>
        <div>
          {choice("ground", { key: "satellite", icon: Satellite, title: t("Спутник", "Satellite") }, !ground, () =>
            onGround(),
          )}
          {GROUNDS.map((g) => choice("ground", g, g.key === ground?.key, () => onGround(g)))}
        </div>
        {canFade && (
          <label className="fade" title={t("Яркость цвета", "Colour strength")}>
            <Contrast size={16} aria-hidden />
            <input
              type="range"
              aria-label={t("Яркость цвета", "Colour strength")}
              min="0"
              max="1"
              step="0.05"
              value={strength}
              onChange={(e) => onStrength(e.target.valueAsNumber)}
            />
          </label>
        )}
      </fieldset>
      <fieldset className="layers">
        <legend className="sr-only">{t("Показатель", "Figure")}</legend>
        <div>{METRICS.map((m) => choice("figure", m, !ground && m.key === metric, () => onMetric(m.key)))}</div>
      </fieldset>
    </div>
  );
}
