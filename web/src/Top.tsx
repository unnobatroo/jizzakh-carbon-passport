import { FolderGit2, Globe, Menu } from "lucide-react";
import type { ReactNode } from "react";
import { type Area, REGION, type Run } from "./api";
import { useCurrentFamily } from "./Family";
import { areaName, isCity, LOCALE, shortName } from "./format";
import { Draft } from "./Info";
import { OTHER, remember, t } from "./lang";
import { REPO } from "./sources";
import type { View } from "./view";

type TopProps = View & {
  run: Run;
  areas: Area[];
  /** What the address says before the area, on a page that is not the main one. */
  page?: string;
  families: { id: string; name: string }[];
  cards?: unknown;
  onArea: (code: string) => void;
  onYear: (year: number) => void;
  children?: ReactNode;
};

/** The bar over every page, with links to that page's own `families`. `children` stands before the name. */
export function Top({ run, areas, code, year, page = "", families, cards, onArea, onYear, children }: TopProps) {
  const current = useCurrentFamily(families, cards);
  return (
    <header className="top">
      {children}
      <div className="title">
        <strong>{t("Углеродный паспорт", "Carbon passport")}</strong>
        {!run.is_published && <Draft />}
        <Code />
      </div>
      <div className="view">
        <select aria-label={t("Территория", "Area")} value={code} onChange={(e) => onArea(e.target.value)}>
          <option value={REGION}>{areaName(areas.find((a) => a.unit.code === REGION)!.unit)}</option>
          <optgroup label={t("Город", "City")}>{options(areas.filter(({ unit }) => isCity(unit)))}</optgroup>
          <optgroup label={t("Районы", "Districts")}>
            {options(areas.filter(({ unit }) => unit.code !== REGION && !isCity(unit)))}
          </optgroup>
        </select>
        <select aria-label={t("Год", "Year")} value={year} onChange={(e) => onYear(Number(e.target.value))}>
          {areas[0]!.years.map((y) => (
            <option key={y.year}>{y.year}</option>
          ))}
        </select>
      </div>
      <button type="button" className="menu" popoverTarget="menu" aria-label={t("Разделы", "Sections")}>
        <Menu size={18} aria-hidden />
      </button>
      {/* biome-ignore lint/a11y/useKeyWithClickEvents: Enter on a link is a click too */}
      <nav
        id="menu"
        popover="auto"
        aria-label={t("Разделы", "Sections")}
        onClick={(e) => e.currentTarget.hidePopover()}
      >
        {families.map(({ id, name }) => (
          <a key={id} href={`#${id}`} aria-current={current === id || undefined}>
            {name}
          </a>
        ))}
        <Code />
      </nav>
      {!window.SNAPSHOT && (
        <a
          className="lang"
          href={`?${page}area=${code}&year=${year}&lang=${OTHER}`}
          hrefLang={OTHER}
          lang={OTHER}
          aria-label={t("English version", "Русская версия")}
          onClick={() => remember(OTHER)}
        >
          <Globe size={16} aria-hidden /> {t("EN", "РУ")}
        </a>
      )}
    </header>
  );
}

/** Beside the name, or in the menu where the name has no room. */
const Code = () => (
  <a className="code" href={REPO} title="GitHub">
    <FolderGit2 size={16} aria-hidden /> <span>GitHub</span>
  </a>
);

/** In the alphabet of the page's language: the API sorts by the English names. */
const options = (areas: Area[]) =>
  areas
    .map(({ unit }) => ({ code: unit.code, name: shortName(unit) }))
    .sort((a, b) => a.name.localeCompare(b.name, LOCALE))
    .map(({ code, name }) => (
      <option key={code} value={code}>
        {name}
      </option>
    ));
