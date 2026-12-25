import { LineChart } from "echarts/charts";
import { GridComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent } from "echarts/components";
import { init, use } from "echarts/core";
import { SVGRenderer } from "echarts/renderers";
import { useEffect, useRef } from "react";
import { type Area, describe, type Layer, number, type Plant, range } from "./data";

use([LineChart, GridComponent, MarkAreaComponent, MarkLineComponent, TooltipComponent, SVGRenderer]);

const INK = "#16242b";
const MUTED = "#52636b";

export function Series({ area, layer, plants, year }: { area: Area; layer: Layer; plants: Plant[]; year: number }) {
  const box = useRef<HTMLDivElement>(null);
  const notes = area.notes.filter((n) => n.scopes.some((s) => layer.scopes.includes(s))).map((n) => describe(n, plants));

  useEffect(() => {
    const points = area.years.map((y) => ({ year: y.year, ...layer.figure(y) }));
    // Notes that fall on the same step share one line, and its label carries every number.
    const lines = new Map<number, number[]>();
    notes.forEach((n, i) => n.to === null && lines.set(n.from, [...(lines.get(n.from) ?? []), i + 1]));
    const chart = init(box.current!, null, { renderer: "svg" });
    chart.setOption({
      animation: false,
      textStyle: { fontFamily: "Schibsted Grotesk, sans-serif" },
      grid: { left: 4, right: 14, top: 26, bottom: 2, containLabel: true },
      xAxis: {
        type: "value", min: 2015, max: 2025, interval: 2, axisLabel: { formatter: String, color: MUTED }, splitLine: { show: false },
        axisLine: { lineStyle: { color: "#aebabf" } }, axisTick: { show: true },
      },
      yAxis: {
        type: "value", axisLabel: { formatter: (v: number) => v.toLocaleString("en-GB").replace("-", "−"), color: MUTED },
        splitLine: { lineStyle: { color: "#e4eaec" } }, splitNumber: 4,
      },
      tooltip: {
        trigger: "axis", axisPointer: { type: "line", lineStyle: { color: MUTED } }, borderColor: "#d5dde0", padding: [6, 10],
        textStyle: { color: INK, fontSize: 13 },
        formatter: (items: { data: [number, number] }[]) => {
          const p = points.find((x) => x.year === items[0]!.data[0])!;
          return `<strong>${p.year}</strong>: ${number(p.value)} ${layer.unit}<br><span style="color:${MUTED}">${range(p)}</span>`;
        },
      },
      series: [
        { type: "line", stack: "band", stackStrategy: "all", symbol: "none", silent: true, lineStyle: { opacity: 0 }, data: points.map((p) => [p.year, p.low]) },
        {
          type: "line", stack: "band", stackStrategy: "all", symbol: "none", silent: true, lineStyle: { opacity: 0 }, areaStyle: { color: "#0d5c63", opacity: 0.16 },
          data: points.map((p) => [p.year, p.high === null || p.low === null ? null : p.high - p.low]),
        },
        {
          type: "line", symbol: "circle", lineStyle: { color: "#0d5c63", width: 2 },
          data: points.map((p) => ({ value: [p.year, p.value], symbolSize: p.year === year ? 10 : 5, itemStyle: { color: p.year === year ? INK : "#0d5c63" } })),
          markLine: {
            symbol: "none", silent: true, lineStyle: { color: INK, type: [3, 3], width: 1 },
            data: [...lines].map(([x, ids]) => ({ xAxis: x, label: { formatter: ids.join(", "), color: INK, fontWeight: 600, fontSize: 12 } })),
          },
          markArea: {
            silent: true,
            itemStyle: { color: "#52636b", opacity: 0.1 },
            data: notes.flatMap((n, i) => (n.to === null ? [] : [[{ xAxis: n.from, name: String(i + 1), label: { position: "insideTopLeft", color: INK, fontWeight: 600, fontSize: 12 } }, { xAxis: n.to }]])),
          },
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

  const [first, last] = [area.years[0]!, area.years.at(-1)!];
  return (
    <>
      <div
        ref={box} className="chart" role="img"
        aria-label={`${layer.name} from ${number(layer.figure(first).value)} ${layer.unit} in ${first.year} to ${number(layer.figure(last).value)} in ${last.year}`}
      />
      {notes.length > 0 && (
        <ol className="notes">
          {notes.map((n) => (
            <li key={n.when + n.text}><strong>{n.when}</strong> {n.text}</li>
          ))}
        </ol>
      )}
    </>
  );
}
