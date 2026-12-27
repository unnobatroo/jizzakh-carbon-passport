import { ExternalLink, Factory } from "lucide-react";
import type { Plant } from "./api";
import { mass } from "./format";
import { Info } from "./Info";
import { KINDS, siteName } from "./sites";
import { plantName } from "./words";
import { t } from "./lang";

/** A cement plant, dark in the years its kiln runs. */
export function Kiln({ plant, year, isPinned, isNamed }: { plant: Plant; year: number; isPinned: boolean; isNamed: boolean }) {
  const now = plant.years.find((y) => y.year === year);
  const name = plantName(plant.name);
  const state = !now ? t(`Нет данных за ${year} год`, `No data for ${year}`) : !now.cement_t ? t("Ещё не работал", "Not open yet") : now.scope1_tco2e > 0 ? t("Печь работает", "The kiln is running") : t("Печь не работает, только помол", "The kiln is off, the plant only grinds");
  return (
    <Info about={name} className={`plant${now?.scope1_tco2e ? "" : " idle"}${isPinned ? " pinned" : ""}`} trigger={<><Factory size={14} aria-hidden />{isNamed && <span>{name}</span>}</>}>
      <strong>{name}</strong>
      <p>{state}</p>
      {now?.cement_t ? <dl className="rows"><div><dt>{t("Цемент", "Cement")}</dt><dd>{mass(now.cement_t)}</dd></div><div><dt>{t("Прямые выбросы", "Direct emissions")}</dt><dd>{mass(now.scope1_tco2e)}</dd></div></dl> : null}
    </Info>
  );
}

/** A place without a figure: a ring from afar, its icon close up. */
export function Site({ site, isClose }: { site: Plant; isClose: boolean }) {
  const { icon: Icon, name, why } = KINDS[site.kind];
  const isClean = site.kind === "solar";
  return (
    <Info about={`${name}, ${isClean ? t("без выбросов", "no emissions") : t("выбросы неизвестны", "emissions unknown")}`} className="site" trigger={isClose ? <span><Icon size={14} aria-hidden /></span> : isClean ? <Icon size={16} aria-hidden /> : <span />}>
      <strong>{name}</strong>
      {siteName(site.name) && <small>{siteName(site.name)}</small>}
      <p><b>{isClean ? t("Прямых выбросов нет", "No direct emissions") : t("Выбросы неизвестны", "Emissions unknown")}</b></p>
      {why && <p>{why}</p>}
      {site.link && <a href={site.link} target="_blank" rel="noreferrer">{t("Снимки Carbon Mapper", "Carbon Mapper images")} <ExternalLink size={14} aria-label={t("откроется в новой вкладке", "opens in a new tab")} /></a>}
    </Info>
  );
}
