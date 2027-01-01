import { ChevronDown, Cloud, MapPin, RotateCcw, Scale, TreePine, Zap } from "lucide-react";
import { useState } from "react";
import type { AreaYear, Passport, Scope } from "./api";
import { Delta, hasMoved, Moved, signed } from "./Delta";
import { Editable, shown, typedNumber } from "./Editable";
import { Fact } from "./Fact";
import { Family, SOURCES_FAMILY } from "./Family";
import { areaName } from "./format";
import { Draft } from "./Info";
import { t } from "./lang";
import { biggestFirst, PARTS, partOf } from "./parts";
import { type Input, limitsOf, type Row, rowsOf, tonnesOf } from "./rows";
import { SourceList } from "./SourceList";
import { REPO } from "./sources";
import type { Pose } from "./Tortoise";

const GROUPS: { scope: Scope; id: string; name: string; pose: Pose }[] = [
  { scope: "scope_1", id: "emissions", name: t("Выбросы", "Emissions"), pose: "factory" },
  { scope: "lulucf", id: "uptake", name: t("Поглощение", "Uptake"), pose: "sapling" },
  { scope: "scope_2", id: "electricity", name: t("Электричество", "Electricity"), pose: "bulb" },
];
/** The families of this page, for its menu. */
export const NUMBER_FAMILIES = [...GROUPS, SOURCES_FAMILY];

/** The passport as numbers a reader can change. Everything follows at once, here only. */
export function Recalculate({ passport, now }: { passport: Passport; now: AreaYear }) {
  const [typed, setTyped] = useState<Record<string, string>>({});
  const [rows] = useState(() => rowsOf(passport));
  const [limits] = useState(() => limitsOf(rows));
  const limitOf = ({ key }: Input): [min: number, max: number] => {
    const { min, max, over } = limits.get(key)!;
    return [over ? Number(numberOf(over).toPrecision(6)) : min, max];
  };
  /** An empty or untouched field counts as the passport's own number, unrounded, and one beyond its limits as the nearest limit. */
  const numberOf = (input: Input): number => {
    const mine = typed[input.key];
    const number = mine && mine !== shown(input.value) ? typedNumber(mine) : NaN;
    if (Number.isNaN(number)) return input.value;
    const [min, max] = limitOf(input);
    return Math.min(Math.max(number, min), max);
  };
  const results = new Map(rows.map((row) => [row, tonnesOf(row, numberOf)]));
  const sum = (chosen: Row[]) => chosen.reduce((total, row) => total + results.get(row)!, 0);
  /** The note under a figure gives way to its change. */
  const total = (note: string, ...scopes: Scope[]) => {
    const chosen = rows.filter((r) => scopes.includes(r.component.scope));
    const now = sum(chosen);
    const by = now - chosen.reduce((all, r) => all + r.calculation.tco2e, 0);
    return { value: signed(scopes[0]!)(now), note: hasMoved(by) ? <Delta by={by} /> : note };
  };
  const isChanged = rows.some((row) =>
    [...row.amount, ...row.rate, ...row.warming].some((input) => numberOf(input) !== input.value),
  );
  const parts = GROUPS.flatMap(({ scope }) =>
    biggestFirst(now, scope).map(({ part }) => ({
      scope,
      part,
      own: rows
        .filter(({ component: c }) => c.scope === scope && partOf(c) === part)
        .sort((a, b) => Math.abs(b.calculation.tco2e) - Math.abs(a.calculation.tco2e)),
    })),
  ).filter(({ own }) => own.length);

  return (
    <main className="recalculate story">
      <Family id="numbers" name={t("Измените числа", "Change the numbers")} pose="count">
        <section>
          <p className="where">
            <MapPin size={16} aria-hidden /> {areaName(passport.unit)}, {passport.year}
            {t(" год", "")} {!passport.run.is_published && <Draft />}
          </p>
        </section>
      </Family>
      <section className="totals" aria-live="polite">
        <dl className="facts">
          <Fact
            icon={Cloud}
            name={t("Прямые выбросы", "Direct emissions")}
            {...total(t("CO₂-экв.", "CO₂e"), "scope_1")}
          />
          <Fact icon={TreePine} name={t("Поглощение", "Uptake")} {...total("", "lulucf")} />
          <Fact icon={Scale} name={t("Чистый баланс", "Net balance")} {...total("", "scope_1", "lulucf")} />
          <Fact
            icon={Zap}
            name={t("Электричество", "Electricity")}
            {...total(t("не входит в сумму", "not in the total"), "scope_2")}
          />
        </dl>
        <button type="button" disabled={!isChanged} onClick={() => setTyped({})}>
          <RotateCcw size={16} aria-hidden /> <span>{t("Сбросить", "Reset")}</span>
        </button>
      </section>
      {GROUPS.map(({ scope, ...family }) => (
        <Family key={scope} {...family}>
          <section>
            <div className="parts">
              {parts
                .filter((p) => p.scope === scope)
                .map(({ part, own }) => {
                  const { name, icon: Icon, ink } = PARTS[part]!;
                  const isFirst = own === parts[0]!.own;
                  return (
                    <details key={part} className="part" open={isFirst}>
                      <summary>
                        <Icon size={16} color={ink} aria-hidden />
                        <span className="name">{name}</span>
                        <Moved
                          now={sum(own)}
                          was={own.reduce((all, r) => all + r.calculation.tco2e, 0)}
                          scope={scope}
                        />
                        <ChevronDown size={16} aria-hidden className="chevron" />
                      </summary>
                      <div className="formulas">
                        {own.map((row, i) => (
                          <Editable
                            key={`${row.component.subsector} ${row.calculation.plant} ${row.calculation.gas}`}
                            row={row}
                            now={results.get(row)!}
                            isOpen={isFirst && i === 0}
                            year={passport.year}
                            {...{ typed, numberOf, limitOf }}
                            onType={(key, text) => setTyped((was) => ({ ...was, [key]: text }))}
                          />
                        ))}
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
          <p className="fine">
            {t("Тот же расчёт на Python:", "The same calculation in Python:")}{" "}
            <a href={`${REPO}/blob/main/notebook/passport.py`}>{t("блокнот marimo", "a marimo notebook")}</a>.
          </p>
        </section>
      </Family>
    </main>
  );
}
