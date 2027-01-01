import { ChevronDown } from "lucide-react";
import { useId } from "react";
import { Named } from "./Cite";
import { Moved } from "./Delta";
import { exact, exactPercent, LOCALE } from "./format";
import { t } from "./lang";
import type { Input, Row } from "./rows";
import { type Cite, countCites, factorCites, shareCites, stepCites, warmingCite } from "./sources";
import { componentName, gasName, plantName, SIGNS, sharedBy, stepName, unitName } from "./words";

/** A number as its field shows it. */
export const shown = (value: number) =>
  value.toLocaleString(LOCALE, { maximumSignificantDigits: 6, useGrouping: false });
const told = (value: number) => value.toLocaleString(LOCALE, { maximumSignificantDigits: 6 });
/** A number as people type it: spaces between thousands, a comma or a point before decimals. */
export const typedNumber = (text: string) =>
  /^[-−]?\d*[.,]?\d*$/.test(text) ? Number(text.replace(",", ".").replace("−", "-")) : NaN;

type Props = {
  row: Row;
  now: number;
  isOpen: boolean;
  year: number;
  typed: Record<string, string>;
  numberOf: (input: Input) => number;
  limitOf: (input: Input) => [min: number, max: number];
  onType: (key: string, text: string) => void;
};

/** One row of the calculation: its numbers in order, each in a field, with its source. */
export function Editable({ row, now, isOpen, year, typed, numberOf, limitOf, onType }: Props) {
  const id = useId();
  const { component, calculation, amount, rate, warming, share } = row;
  const { plant, gas, shared_by } = calculation;
  const title = `${componentName(component.subsector)}${plant ? `, ${plantName(plant)}` : ""}`;
  const steps = (inputs: Input[], isFirst = false) =>
    inputs.map((input, i) => {
      const [name, cites] = wordsOf(input, row);
      const { key, value, unit, isFixed, op } = input;
      const when = input.year === year ? "" : t(`за ${input.year} год`, `for ${input.year}`);
      const text = typed[key] || shown(value);
      const [min, max] = limitOf(input);
      const isWrong = text !== shown(value) && !(typedNumber(text) >= min && typedNumber(text) <= max);
      const hint = `${id} ${key}${op}`.replace(/\s/g, "-");
      return (
        <div key={key + op}>
          <dt>
            <Named name={name} cites={cites} />
            {when && <small>{when}</small>}
            {input.name === "kiln_gas" || input.name === "plant_electricity" ? (
              <small>
                {t(
                  "из строк заводов, за правками там не следует",
                  "from the plants’ rows, does not follow changes there",
                )}
              </small>
            ) : null}
          </dt>
          <dd>
            <i>{isFirst && i === 0 ? "" : SIGNS[op]}</i>
            {isFixed ? (
              <b>{exact(value)}</b>
            ) : (
              <input
                inputMode="decimal"
                autoComplete="off"
                aria-label={[`${title} ${gasName(gas)}`, name, when].filter(Boolean).join(", ")}
                placeholder={shown(value)}
                value={typed[key] ?? shown(value)}
                data-changed={numberOf(input) !== value || undefined}
                aria-invalid={isWrong}
                aria-describedby={isWrong ? hint : undefined}
                onChange={(e) => onType(key, e.target.value.replace(/\s/g, ""))}
                onBlur={() => isWrong && onType(key, shown(numberOf(input)))}
              />
            )}
            <small>{unitName(unit)}</small>
            {isWrong && <em id={hint}>{t(`От ${told(min)} до ${told(max)}`, `From ${told(min)} to ${told(max)}`)}</em>}
          </dd>
        </div>
      );
    });
  return (
    <details className="editable" open={isOpen}>
      <summary>
        <span className="name">
          {title} <small>{gasName(gas)}</small>
        </span>
        <Moved now={now} was={calculation.tco2e} scope={component.scope} />
        <ChevronDown size={16} aria-hidden className="chevron" />
      </summary>
      <dl className="ledger">
        {steps(amount, true)}
        {share !== 1 && (
          <div>
            <dt>
              <Named name={t("Доля района", "District’s share")} cites={shared_by ? shareCites(shared_by) : []} />
              {shared_by && <small>{sharedBy(shared_by)}</small>}
            </dt>
            <dd>
              <i>×</i>
              <b>{exactPercent(share)}</b>
              <small />
            </dd>
          </div>
        )}
        {steps(rate)}
        {steps(warming)}
      </dl>
    </details>
  );
}

function wordsOf(input: Input, { component, calculation }: Row): [name: string, cites: Cite[]] {
  const { kind, name, value } = input;
  if (kind === "count") return [t("Количество", "Amount"), countCites(component)];
  if (kind === "factor") return [t("Коэффициент", "Factor"), factorCites(component.subsector, calculation)];
  if (kind === "warming")
    return [`${t("ПГП", "GWP")} ${gasName(calculation.gas)}`, [warmingCite(calculation.gas, value)]];
  return [stepName(name), stepCites(input, component.subsector)];
}
