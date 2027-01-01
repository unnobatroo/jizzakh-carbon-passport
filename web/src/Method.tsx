import { ChevronDown, Sigma } from "lucide-react";
import { Heading } from "./Heading";
import { t } from "./lang";
import { PARTS } from "./parts";
import { names } from "./words";

/** One formula per subject, from the list the workbook and the notebook share. Each opens to the standard behind it and to what is our own. */
export const Method = () => (
  <section id="method">
    <Heading icon={Sigma} title={t("Формулы", "Formulas")} />
    <p>{t("Основа: руководство МГЭИК 2006 года.", "Based on the 2006 IPCC Guidelines.")}</p>
    <div className="method">
      {names.method.map(({ part, name, formula, basis, own }) => {
        const { icon: Icon = Sigma, ink } = PARTS[part] ?? {};
        return (
          <details key={name} name="method">
            <summary>
              <Icon size={16} color={ink} aria-hidden />
              <span className="name">{name}</span>
              <span>{formula}</span>
              {own && <small>{t("наш шаг", "own step")}</small>}
              <ChevronDown size={16} aria-hidden className="chevron" />
            </summary>
            <p>{basis}</p>
            {own && (
              <p>
                <b>{t("Наш шаг.", "Own step.")}</b> {own}
              </p>
            )}
          </details>
        );
      })}
    </div>
    <p>
      {t(
        "Диапазоны рассчитаны на 95%. Часть из них — оценка составителей.",
        "Ranges are at 95%. Some of them are the authors’ own estimates.",
      )}
    </p>
  </section>
);
