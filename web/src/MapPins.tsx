import { ExternalLink, Factory, Flame, Package, PowerOff } from "lucide-react";
import type { Plant } from "./api";
import { mass } from "./format";
import { CardHead, Info } from "./Info";
import { PARTS } from "./parts";
import { KINDS, siteName } from "./sites";
import { plantName } from "./words";
import { t } from "./lang";

/** A cement plant, dark in the years its kiln runs. */
export function Kiln({
  plant,
  year,
  isPinned,
  isNamed,
}: {
  plant: Plant;
  year: number;
  isPinned: boolean;
  isNamed: boolean;
}) {
  const now = plant.years.find((y) => y.year === year);
  const name = plantName(plant.name);
  const isHot = !!now && now.scope1_tco2e > 0;
  return (
    <Info
      about={name}
      className={`plant${isHot ? "" : " idle"}${isPinned ? " pinned" : ""}`}
      trigger={
        <>
          <Factory size={14} aria-hidden />
          {isNamed && <span>{name}</span>}
        </>
      }
    >
      <CardHead icon={Factory} ink={PARTS.cement!.ink} title={name} />
      {now?.cement_t ? (
        <>
          <p className="figure">
            <b>{mass(now.scope1_tco2e)}</b> <small>{t("прямые выбросы", "direct emissions")}</small>
          </p>
          <ul className="signs">
            <li>
              {isHot ? (
                <Flame size={14} color={PARTS.stationary_energy!.ink} aria-hidden />
              ) : (
                <PowerOff size={14} aria-hidden />
              )}{" "}
              {isHot
                ? t("Печь работает", "The kiln is running")
                : t("Печь не работает, только помол", "The kiln is off, grinding only")}
            </li>
            <li>
              <Package size={14} aria-hidden /> {t(`${mass(now.cement_t)} цемента`, `${mass(now.cement_t)} of cement`)}
            </li>
          </ul>
        </>
      ) : (
        <p>
          {now
            ? t(`В ${year} году ещё не работал`, `Not open yet in ${year}`)
            : t(`Нет данных за ${year} год`, `No data for ${year}`)}
        </p>
      )}
    </Info>
  );
}

/** A place without a figure: a ring from afar, its icon close up. */
export function Site({ site, isClose }: { site: Plant; isClose: boolean }) {
  const { icon: Icon, ink, name, why } = KINDS[site.kind];
  const isClean = site.kind === "solar";
  const own = siteName(site.name);
  const [title, note] = own && site.kind !== "dump" ? [own, name] : [name, own]; // a dump is named only by its town
  return (
    <Info
      about={`${name}, ${isClean ? t("без выбросов", "no emissions") : t("выбросы неизвестны", "emissions unknown")}`}
      className="site"
      trigger={
        isClose ? (
          <span>
            <Icon size={14} aria-hidden />
          </span>
        ) : isClean ? (
          <Icon size={16} aria-hidden />
        ) : (
          <span />
        )
      }
    >
      <CardHead icon={Icon} ink={ink} title={title} note={note} />
      <p>
        <b>
          {isClean ? t("Прямых выбросов нет", "No direct emissions") : t("Выбросы неизвестны", "Emissions unknown")}
        </b>
      </p>
      {why && <p className="why">{why}</p>}
      {site.link && (
        <a href={`${site.link}/#14/${site.lat}/${site.lon}`} target="_blank" rel="noreferrer">
          {t("Снимки Carbon Mapper", "Carbon Mapper images")}{" "}
          <ExternalLink size={14} aria-label={t("откроется в новой вкладке", "opens in a new tab")} />
        </a>
      )}
    </Info>
  );
}
