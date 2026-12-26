import { METRICS } from "./metrics";
import { t } from "./lang";

/** What the map shows. */
export const Layers = ({ chosen, onChoose }: { chosen: string; onChoose: (key: string) => void }) => (
  <fieldset className="layers">
    <legend className="sr-only">{t("Показать на карте", "Show on the map")}</legend>
    {METRICS.map(({ key, icon: Icon, title }) => (
      <label key={key} title={title}><input type="radio" name="layer" checked={key === chosen} onChange={() => onChoose(key)} /><Icon size={16} aria-hidden /><span>{title}</span></label>
    ))}
  </fieldset>
);
