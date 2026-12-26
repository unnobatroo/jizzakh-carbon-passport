import type { LucideIcon } from "lucide-react";
import { GROUNDS } from "./grounds";
import { t } from "./lang";
import { METRICS } from "./metrics";

/** What the map shows: a figure for each district, or one of the maps behind the figures. */
export const Layers = ({ chosen, onChoose }: { chosen: string; onChoose: (key: string) => void }) => {
  const choice = ({ key, icon: Icon, title }: { key: string; icon: LucideIcon; title: string }) => (
    <label key={key} title={title}><input type="radio" name="layer" checked={key === chosen} onChange={() => onChoose(key)} /><Icon size={16} aria-hidden /><span>{title}</span></label>
  );
  return (
    <fieldset className="layers">
      <legend className="sr-only">{t("Показать на карте", "Show on the map")}</legend>
      {METRICS.map(choice)}
      <hr />
      {GROUNDS.map(choice)}
    </fieldset>
  );
};
