import { ChevronDown, Cloud, MapPin, RotateCcw, Scale, TreePine, Zap } from "lucide-react";
import { useState } from "react";
import type { AreaYear, Passport, Scope } from "./api";
import { Named } from "./Cite";
import { areaName, change, exact, exactPercent, LOCALE, mass } from "./format";
import { Family, SOURCES_FAMILY } from "./Family";
import { Draft } from "./Info";
import { biggestFirst, PARTS, partOf } from "./parts";
import { type Input, type Row, rowsOf, tonnesOf } from "./rows";
import { Fact } from "./Story";
import { SourceList } from "./SourceList";
import type { Pose } from "./Tortoise";
import { type Cite, countCites, factorCites, REPO, shareCites, stepCites, warmingCite } from "./sources";
import { componentName, gasName, plantName, sharedBy, stepName, unitName } from "./words";
import { t } from "./lang";

const GROUPS: { scope: Scope; id: string; name: string; pose: Pose }[] = [
  { scope: "scope_1", id: "emissions", name: t("Выбросы", "Emissions"), pose: "factory" },
  { scope: "lulucf", id: "uptake", name: t("Поглощение", "Uptake"), pose: "sapling" },
  { scope: "scope_2", id: "electricity", name: t("Электричество", "Electricity"), pose: "bulb" },
];
/** The families of this page, for its menu. */
export const NUMBER_FAMILIES = [...GROUPS, SOURCES_FAMILY];

const shown = (value: number) => value.toLocaleString(LOCALE, { maximumSignificantDigits: 6, useGrouping: false });
/** A number as people type it: spaces between thousands, a comma or a point before decimals. */
const typedNumber = (text: string) => Number(text.replace(",", "."));
const isTypable = (text: string) => /^\d*[.,]?\d*$/.test(text);

/** The passport as numbers a reader can change. Everything follows at once, here only. */
export function Recalculate({ passport, now }: { passport: Passport; now: AreaYear }) {
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [rows] = useState(() => rowsOf(passport));
  /** An empty or untouched field counts as the passport's own number, unrounded. */
  const valueOf = ({ key, value }: Input) => {
    const mine = typed[key];
    return mine === undefined || mine === "" || mine === shown(value) || !Number.isFinite(typedNumber(mine)) ? value : typedNumber(mine);
  };
  const results = new Map(rows.map((row) => [row, tonnesOf(row, valueOf)]));
  const sum = (chosen: Row[]) => chosen.reduce((total, row) => total + results.get(row)!, 0);
  /** The note under a figure gives way to its change. */
  const total = (note: string, ...scopes: Scope[]) => {
    const chosen = rows.filter((r) => scopes.includes(r.component.scope));
    const now = sum(chosen);
    const by = now - chosen.reduce((all, r) => all + r.calculation.tco2e, 0);
    return { value: signed(scopes[0]!)(now), note: hasMoved(by) ? <span className="moved">{change(by)}</span> : note };
  };
  const isChanged = rows.some((row) => [...row.amount, ...row.rate, ...row.warming].some((input) => valueOf(input) !== input.value));
  const parts = GROUPS.flatMap(({ scope }) => biggestFirst(now, scope).map(({ part }) => ({
    scope, part, own: rows.filter(({ component: c }) => c.scope === scope && partOf(c) === part).sort((a, b) => Math.abs(b.calculation.tco2e) - Math.abs(a.calculation.tco2e)),
  }))).filter(({ own }) => own.length);

  return (
    <main className="recalculate story">
      <Family id="numbers" name={t("Измените числа", "Change the numbers")} pose="count">
        <section>
          <p className="where"><MapPin size={16} aria-hidden /> {areaName(passport.unit)}, {passport.year}{t(" год", "")} {!passport.run.is_published && <Draft />}</p>
          <p>{t("Откройте строку и впишите своё число: итоги пересчитаются сразу. На сайте ничего не изменится.", "Open a row and type your own number: the totals follow at once. Nothing changes on the site.")}</p>
        </section>
      </Family>
      <section className="totals" aria-live="polite">
        <dl className="facts">
          <Fact icon={Cloud} name={t("Прямые выбросы", "Direct emissions")} {...total(t("CO₂-экв.", "CO₂e"), "scope_1")} />
          <Fact icon={TreePine} name={t("Поглощение", "Uptake")} {...total(t("сады и лес", "orchards and forest"), "lulucf")} />
          <Fact icon={Scale} name={t("Чистый баланс", "Net balance")} {...total(t("с поглощением", "with uptake"), "scope_1", "lulucf")} />
          <Fact icon={Zap} name={t("Электричество", "Electricity")} {...total(t("не входит в сумму", "not in the total"), "scope_2")} />
        </dl>
        <button type="button" disabled={!isChanged} onClick={() => setTyped({})}><RotateCcw size={16} aria-hidden /> <span>{t("Сбросить", "Reset")}</span></button>
      </section>
      {GROUPS.map(({ scope, ...family }) => (
        <Family key={scope} {...family}>
          <section>
            <div className="parts">
              {parts.filter((p) => p.scope === scope).map(({ part, own }) => {
                const { name, icon: Icon, ink } = PARTS[part]!;
                const isFirst = own === parts[0]!.own;
                return (
                  <details key={part} className="part" open={isFirst}>
                    <summary>
                      <Icon size={16} color={ink} aria-hidden />
                      <span className="name">{name}</span>
                      <Moved now={sum(own)} was={own.reduce((all, r) => all + r.calculation.tco2e, 0)} scope={scope} />
                      <ChevronDown size={16} aria-hidden className="chevron" />
                    </summary>
                    <div className="formulas">
                      {own.map((row, i) => <Editable key={`${row.component.subsector} ${row.calculation.plant} ${row.calculation.gas}`} row={row} now={results.get(row)!} isOpen={isFirst && i === 0} year={passport.year} typed={typed} valueOf={valueOf} onType={(key, text) => setTyped((was) => ({ ...was, [key]: text }))} />)}
                    </div>
                  </details>
                );
              })}
            </div>
          </section>
        </Family>
      ))}
      <Family {...SOURCES_FAMILY} pose="read">
        <section>
          <SourceList passport={passport} />
          <p className="fine">{t("Тот же расчёт на Python:", "The same calculation in Python:")} <a href={`${REPO}/blob/main/notebook/passport.py`}>{t("блокнот marimo", "a marimo notebook")}</a>.</p>
        </section>
      </Family>
    </main>
  );
}

const hasMoved = (by: number) => Math.abs(by) >= 0.5;

/** Land can take up or give off: there a plus is written out. */
const signed = (scope: Scope) => (scope === "lulucf" ? change : mass);

/** The tonnes now, and how far they moved from the passport. */
const Moved = ({ now, was, scope }: { now: number; was: number; scope: Scope }) => (
  <b>{signed(scope)(now)}{hasMoved(now - was) && <small className="moved">{change(now - was)}</small>}</b>
);

const SIGNS = { x: "×", "/": "÷", "+": "+", "-": "−", min: "≤" };

type EditableProps = { row: Row; now: number; isOpen: boolean; year: number; typed: Record<string, string>; valueOf: (input: Input) => number; onType: (key: string, text: string) => void };

/** One row of the calculation: its numbers in order, each in a field, with its source. */
function Editable({ row, now, isOpen, year, typed, valueOf, onType }: EditableProps) {
  const { component, calculation, amount, rate, warming, share } = row;
  const { plant, gas, shared_by } = calculation;
  const title = `${componentName(component.subsector)}${plant ? `, ${plantName(plant)}` : ""}`;
  const steps = (inputs: Input[], isFirst = false) => inputs.map((input, i) => {
    const [name, cites] = wordsOf(input, row);
    const { key, value, unit, isFixed, op } = input;
    const when = input.year === year ? "" : t(`за ${input.year} год`, `for ${input.year}`);
    return (
      <div key={key + op}>
        <dt><Named name={name} cites={cites} />{when && <small>{when}</small>}{input.name === "kiln_gas" || input.name === "plant_electricity" ? <small>{t("из строк заводов, за правками там не следует", "from the plants’ rows, does not follow changes there")}</small> : null}</dt>
        <dd>
          <i>{isFirst && i === 0 ? "" : SIGNS[op]}</i>
          {isFixed ? <b>{exact(value)}</b> : <input inputMode="decimal" autoComplete="off" aria-label={[`${title} ${gasName(gas)}`, name, when].filter(Boolean).join(", ")} placeholder={shown(value)} value={typed[key] ?? shown(value)} data-changed={valueOf(input) !== value || undefined} onChange={(e) => { const text = e.target.value.replace(/\s/g, ""); if (isTypable(text)) onType(key, text); }} />}
          <small>{unitName(unit)}</small>
        </dd>
      </div>
    );
  });
  return (
    <details className="editable" open={isOpen}>
      <summary>
        <span className="name">{title} <small>{gasName(gas)}</small></span>
        <Moved now={now} was={calculation.tco2e} scope={component.scope} />
        <ChevronDown size={16} aria-hidden className="chevron" />
      </summary>
      <dl className="ledger">
        {steps(amount, true)}
        {share !== 1 && <div><dt><Named name={t("Доля района", "District’s share")} cites={shared_by ? shareCites(shared_by) : []} />{shared_by && <small>{sharedBy(shared_by)}</small>}</dt><dd><i>×</i><b>{exactPercent(share)}</b><small /></dd></div>}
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
  if (kind === "warming") return [`${t("ПГП", "GWP")} ${gasName(calculation.gas)}`, [warmingCite(calculation.gas, value)]];
  return [stepName(name), stepCites(input, component.subsector)];
}
