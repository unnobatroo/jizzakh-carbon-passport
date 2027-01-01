import { TreePine } from "lucide-react";
import type { AreaYear, Component } from "./api";
import { change, LOCALE, mass, percent, range } from "./format";
import { Heading } from "./Heading";
import { t } from "./lang";
import { More } from "./More";
import { EMITTED } from "./metrics";
import { PartList } from "./PartList";
import { biggestFirst, PARTS } from "./parts";

/** What trees take up, beside what is emitted. Green cover stands apart, because it is never subtracted. */
export function Uptake({ now, components }: { now: AreaYear; components: Component[] }) {
  const emitted = now.gross_scope1_tco2e.value ?? 0;
  const land = now.lulucf_net_flux_tco2e.value ?? 0;
  const removed = Math.max(0, -land);
  const uptake = land > 0 ? change(land) : mass(removed);
  return (
    <section id="trees">
      <Heading icon={TreePine} title={t("Поглощение", "Uptake")}>
        {change(land)}
      </Heading>
      <div
        className="balance"
        role="img"
        aria-label={`${t("Выбросы", "Emissions")} ${mass(emitted)}, ${t("поглощение", "uptake")} ${uptake}`}
      >
        <span>{t("Выбросы", "Emissions")}</span>
        <i style={{ width: "100%", background: EMITTED }} />
        <b>{mass(emitted)}</b>
        <span>{t("Поглощение", "Uptake")}</span>
        <i style={{ width: `${(100 * removed) / emitted}%`, background: PARTS.orchards!.colour }} />
        <b>{uptake}</b>
      </div>
      <p>
        {t("Чистый баланс", "Net balance")}: <b>{mass(now.net_territorial_tco2e.value ?? 0)}</b>,{" "}
        {t("диапазон", "range")} {range(now.net_territorial_tco2e)}.
      </p>
      <PartList parts={biggestFirst(now, "lulucf")} components={components} year={now.year} />
      <p>
        {t(
          "Поглощение садов, вероятно, завышено. В расчёте коэффициент МГЭИК 2006 года, как в кадастре. С коэффициентом 2019 года сады области поглотили бы в 2025 году около 24 тыс. т.",
          "Orchard uptake is probably overstated. The calculation uses the IPCC factor of 2006, as the national inventory does. With the 2019 factor, the region’s orchards would have taken up about 24 kt in 2025.",
        )}
      </p>
      <More title={t("Зелёный покров", "Green cover")}>
        <dl className="rows">
          <div>
            <dt>{t("Доля зелёного покрова с посевами", "Green cover, crops included")}</dt>
            <dd>
              {now.vegetation_cover_pct === null
                ? t("карты нет до 2017 года", "no map before 2017")
                : percent(now.vegetation_cover_pct / 100)}
            </dd>
          </div>
          <div>
            <dt>{t("Индекс NDVI в пик сезона", "NDVI at the peak of the season")}</dt>
            <dd>
              {now.ndvi_p90 === null
                ? t("нет данных до 2019 года", "no data before 2019")
                : now.ndvi_p90.toLocaleString(LOCALE, { maximumFractionDigits: 2 })}
            </dd>
          </div>
          <div>
            <dt>{t("Запас углерода в лесу", "Carbon stock in forests")}</dt>
            <dd>
              {now.biomass_stock_tc === null
                ? t("не рассчитан до 2017 года", "not calculated before 2017")
                : mass(now.biomass_stock_tc)}
            </dd>
          </div>
        </dl>
      </More>
    </section>
  );
}
