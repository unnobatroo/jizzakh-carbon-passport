import { LineChart } from "echarts/charts";
import { GridComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import { init, use } from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { type CSSProperties, useEffect, useRef } from "react";
import type { Area, Plant } from "./api";
import { number, range } from "./format";
import { Info } from "./Info";
import type { Layer } from "./layers";
import { describe } from "./notes";

use([LineChart, GridComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent, SVGRenderer]);

const [INK, MUTED, LINE] = ["#21201c", "#63635e", "#e4e2dd"];
/** Space beside the plot, shared with the slider and the year labels in styles.css (--left, --right). */
const [LEFT, RIGHT] = [48, 18];

type Props = { area: Area; layer: Layer; plants: Plant[]; year: number; onYear: (year: number) => void };

/** The chosen figure over time. The slider under it lies on the same axis, so it moves along the line. */
export function Timeline({ area, layer, plants, year, onYear }: Props) {
  const box = useRef<HTMLDivElement>(null);
  const [first, last] = [area.years[0]!.year, area.years.at(-1)!.year];
  const notes = area.notes.filter((n) => n.scopes.some((s) => layer.scopes.includes(s))).map((n) => describe(n, plants));

  useEffect(() => {
    const points = area.years.map((y) => ({ year: y.year, ...layer.figure(y) }));
    const chart = init(box.current!, null, { renderer: "svg" });
    const hidden = { type: "line", stack: "range", stackStrategy: "all", symbol: "none", silent: true, lineStyle: { opacity: 0 } } as const;
    chart.setOption({
      animation: false,
      textStyle: { fontFamily: "Schibsted Grotesk, sans-serif" },
      grid: { left: LEFT, right: RIGHT, top: 10, bottom: 4 },
      xAxis: { type: "value", min: first, max: last, axisLabel: { show: false }, splitLine: { show: false }, axisTick: { show: false }, axisLine: { lineStyle: { color: MUTED } } },
      yAxis: { type: "value", splitNumber: 2, axisLabel: { color: MUTED, formatter: (v: number) => v.toLocaleString("en-GB").replace("-", "−") }, splitLine: { lineStyle: { color: LINE } } },
      tooltip: {
        trigger: "axis", borderColor: LINE, padding: [6, 10], textStyle: { color: INK, fontSize: 13 }, axisPointer: { lineStyle: { color: MUTED } },
        formatter: (items: { data: { value: [number, number] } }[]) => {
          const p = points.find((x) => x.year === items.at(-1)!.data.value[0])!;
          return `<b>${p.year}: ${number(p.value)} ${layer.unit}</b><br>${range(p)}`;
        },
      },
      series: [
        { ...hidden, data: points.map((p) => ({ value: [p.year, p.low] })) },
        { ...hidden, areaStyle: { color: INK, opacity: 0.12 }, data: points.map((p) => ({ value: [p.year, p.high === null || p.low === null ? null : p.high - p.low] })) },
        {
          type: "line", symbol: "circle", lineStyle: { color: INK, width: 2 },
          data: points.map((p) => ({ value: [p.year, p.value], symbolSize: p.year === year ? 12 : 4, itemStyle: { color: INK } })),
          markLine: { symbol: "none", silent: true, label: { show: false }, lineStyle: { color: MUTED, type: [3, 3], width: 1 }, data: notes.filter((n) => n.to === null).map((n) => ({ xAxis: n.from })) },
          markArea: { silent: true, itemStyle: { color: MUTED, opacity: 0.1 }, data: notes.flatMap((n) => (n.to === null ? [] : [[{ xAxis: n.from }, { xAxis: n.to }]])) },
        },
      ],
    });
    const resize = new ResizeObserver(() => chart.resize());
    resize.observe(box.current!);
    return () => {
      resize.disconnect();
      chart.dispose();
    };
  });

  /** Notes that start together would lie on each other, so each later one stands a pin's width further right. */
  const pins = notes.map((n, i) => ({ ...n, share: Math.max(0, (n.from - first) / (last - first)), shift: notes.slice(0, i).filter((other) => Math.abs(other.from - n.from) < 0.6).length }));
  return (
    <section className="card timeline" aria-label="Change over the years">
      <header>
        <h2>{layer.name} <span>{layer.unit}, {area.unit.name_en}</span></h2>
        <Info about="this chart"><p>The grey band is the likely range (95%). Numbered marks explain steps that come from the data or from one plant, not from a policy.</p></Info>
      </header>
      <div className="pins">
        {pins.map((n, i) => (
          <Info key={n.when + n.text} about={`${n.when}, note ${i + 1}`} className="pin" trigger={i + 1} style={{ "--share": n.share, "--shift": n.shift } as CSSProperties}>
            <strong>{n.when}</strong>
            <p>{n.text}</p>
          </Info>
        ))}
      </div>
      <div ref={box} className="chart" role="img" aria-label={`${layer.name} from ${number(layer.figure(area.years[0]!).value)} ${layer.unit} in ${first} to ${number(layer.figure(area.years.at(-1)!).value)} in ${last}`} />
      <input type="range" aria-label="Year" min={first} max={last} value={year} onChange={(e) => onYear(Number(e.target.value))} />
      <ol className="years" aria-hidden="true">{area.years.map((y) => <li key={y.year} data-now={y.year === year || undefined}>{y.year}</li>)}</ol>
    </section>
  );
}
