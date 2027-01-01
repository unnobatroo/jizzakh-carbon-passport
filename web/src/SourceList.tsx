import { ChevronDown, ExternalLink } from "lucide-react";
import type { Passport } from "./api";
import { Places } from "./Cite";
import { LOCALE } from "./format";
import { t } from "./lang";
import { PARTS } from "./parts";
import { CHECKS, usesOf } from "./sources";

const day = (iso: string) =>
  new Date(iso)
    .toLocaleDateString(LOCALE, { day: "numeric", month: "long", year: "numeric" })
    .replace(" г.", "")
    .replaceAll(" ", "\u00a0");

/** The list that every small book on the page points to. */
export function SourceList({ passport }: { passport: Passport }) {
  return (
    <>
      <ul className="sources">
        {usesOf(passport.components).map(({ id, title, by, about, icon: Icon, url, cites, parts, copied }) => (
          <li key={id} id={`source-${id}`} tabIndex={-1}>
            <Icon size={16} aria-hidden />
            <div>
              <a href={url} target="_blank" rel="noreferrer">
                {title} <ExternalLink size={14} aria-label={t("откроется в новой вкладке", "opens in a new tab")} />
              </a>
              {about && <p>{about}</p>}
              <small>
                {by}
                {copied && t(`. Копия от ${day(copied)}`, `. Copied on ${day(copied)}`)}
              </small>
              {cites.length > 0 && (
                <details>
                  <summary>
                    {t("Что взято", "What was taken")} <ChevronDown size={16} aria-hidden className="chevron" />
                  </summary>
                  {parts.length > 0 && (
                    <ul className="chips" aria-label={t("Где использован", "Where it is used")}>
                      {parts.map((p) => {
                        const { name, icon: PartIcon, ink } = PARTS[p]!;
                        return (
                          <li key={p}>
                            <PartIcon size={16} color={ink} aria-hidden />
                            {name}
                          </li>
                        );
                      })}
                    </ul>
                  )}
                  <Places cites={cites} />
                </details>
              )}
            </div>
          </li>
        ))}
      </ul>
      <details className="more">
        <summary>
          {t("Только для проверки", "Used only as a check")}: {CHECKS.length}{" "}
          <ChevronDown size={16} aria-hidden className="chevron" />
        </summary>
        <ul className="places">
          {CHECKS.map(({ title, about, url }) => (
            <li key={title}>
              <span>{about}</span>
              <a href={url} target="_blank" rel="noreferrer">
                {title} <ExternalLink size={14} aria-label={t("откроется в новой вкладке", "opens in a new tab")} />
              </a>
            </li>
          ))}
        </ul>
      </details>
      <p className="fine">
        {t("Расчёт", "Run")} {passport.run.version_tag}, {day(passport.run.created_at)}.{" "}
        {t(
          "Содержит изменённые данные Copernicus Sentinel за 2019–2026 годы.",
          "Contains modified Copernicus Sentinel data 2019–2026.",
        )}
      </p>
    </>
  );
}
