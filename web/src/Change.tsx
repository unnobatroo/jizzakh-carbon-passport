import { ChartColumn } from "lucide-react";
import { Fragment } from "react";
import type { Area } from "./api";
import { Delta } from "./Delta";
import { percent } from "./format";
import { Heading } from "./Heading";
import { PARTS } from "./parts";
import { YearColumns } from "./YearColumns";
import { t } from "./lang";

/** How the emissions moved over the years, and which parts moved them. */
export function Change({
  area,
  year,
  open,
  onYear,
}: {
  area: Area;
  year: number;
  open: string;
  onYear: (year: number) => void;
}) {
  const [first, last] = [area.years[0]!, area.years.at(-1)!];
  const total = (y: typeof first) => y.gross_scope1_tco2e.value ?? 0;
  const share = total(last) / total(first) - 1;
  const amount = (y: typeof first, part: string) =>
    y.parts.find((p) => p.scope === "scope_1" && p.part === part)?.tco2e ?? 0;
  const moved = Object.keys(PARTS)
    .map((part) => ({ part, by: amount(last, part) - amount(first, part) }))
    .sort((a, b) => Math.abs(b.by) - Math.abs(a.by))
    .slice(0, 2);
  return (
    <section id="years">
      <Heading icon={ChartColumn} title={t("Выбросы по годам", "Emissions by year")}>
        <Delta by={share}>
          {share > 0 ? "+" : "−"}
          {percent(Math.abs(share))}
        </Delta>{" "}
        {t(`с ${first.year} года`, `since ${first.year}`)}
      </Heading>
      <p>
        {t("Главные изменения", "Largest changes")}:{" "}
        {moved.map(({ part, by }, i) => (
          <Fragment key={part}>
            {i > 0 && ", "}
            {PARTS[part]!.name.toLowerCase()} <Delta by={by} />
          </Fragment>
        ))}
        .
      </p>
      <YearColumns area={area} year={year} open={open} onYear={onYear} />
    </section>
  );
}
