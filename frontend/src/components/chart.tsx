"use client";
import { BarChart, HeatmapChart, LineChart } from "echarts/charts";
import { DataZoomComponent, GridComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, TooltipComponent, VisualMapComponent } from "echarts/components";
import * as echarts from "echarts/core";
import { CanvasRenderer } from "echarts/renderers";
import { useEffect, useRef, useSyncExternalStore } from "react";
import { compact, day, money, num } from "@/lib/format";

echarts.use([BarChart, HeatmapChart, LineChart, GridComponent, TooltipComponent, DataZoomComponent, MarkAreaComponent, MarkLineComponent, MarkPointComponent, VisualMapComponent, CanvasRenderer]);

const subs = new Set<() => void>();
export function toggleTheme() {
  const d = document.documentElement, light = d.dataset.theme !== "light";
  if (light) d.dataset.theme = "light"; else delete d.dataset.theme;
  localStorage.setItem("hz-tema", light ? "light" : "dark");
  subs.forEach((f) => f());
}
export const useTheme = () => useSyncExternalStore((f) => { subs.add(f); return () => subs.delete(f); }, () => document.documentElement.dataset.theme ?? "dark", () => "dark");

type Css = (v: string) => string;
type Opt = echarts.EChartsCoreOption;

export function Chart({ build, h = 280, label, onPick }: { build: (c: Css) => Opt; h?: number; label: string; onPick?: (index: number) => void }) {
  const el = useRef<HTMLDivElement>(null), inst = useRef<echarts.ECharts | null>(null), pick = useRef(onPick);
  const theme = useTheme();
  useEffect(() => { pick.current = onPick; });
  useEffect(() => {
    const c = echarts.init(el.current!);
    inst.current = c;
    c.on("click", (e) => pick.current?.(e.dataIndex as number));
    const ro = new ResizeObserver(() => c.resize());
    ro.observe(el.current!);
    return () => { ro.disconnect(); c.dispose(); };
  }, []);
  useEffect(() => {
    const st = getComputedStyle(document.documentElement), css: Css = (v) => st.getPropertyValue(`--${v}`).trim();
    const still = matchMedia("(prefers-reduced-motion: reduce)").matches;
    inst.current!.setOption({ animation: !still, animationDuration: 300, textStyle: { fontFamily: "Onest Variable, system-ui, sans-serif", color: css("muted") }, ...build(css) }, true);
  }, [build, theme]);
  return <div ref={el} role="img" aria-label={label} style={{ height: h }} className="w-full" />;
}

const axis = (c: Css) => ({ axisLine: { lineStyle: { color: c("line") } }, axisTick: { show: false }, axisLabel: { color: c("muted"), fontSize: 12 }, splitLine: { show: false } });
const tip = (c: Css) => ({ backgroundColor: c("raised"), borderColor: c("line"), textStyle: { color: c("ink"), fontSize: 13 }, extraCssText: "box-shadow:0 4px 16px rgba(13,13,13,.35);border-radius:8px" });
const esc = (s: string) => s.replace(/[&<>"]/g, (x) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" })[x]!);
const line = (color: string, k: string, v: string) => `<div style="display:flex;gap:16px;justify-content:space-between"><span><span style="display:inline-block;width:10px;height:3px;background:${color};margin-right:6px;vertical-align:middle"></span>${esc(k)}</span><b>${v}</b></div>`;

export type Serie = { name: string; color: string; data: (number | null)[]; width?: number; dash?: boolean };
/** Series en el tiempo. `today` traza la frontera entre lo observado y lo pronosticado, el elemento distintivo de la plataforma. */
export function timeline({ dates, series, band, today, marks = [], unit = "money", zoom }: {
  dates: string[]; series: Serie[]; band?: { lo: (number | null)[]; hi: (number | null)[] }; today?: string; marks?: { date: string; name: string }[]; unit?: "money" | "units"; zoom?: boolean;
}) {
  const f = (v: number) => unit === "money" ? money(v) : num(v, 1);
  return (c: Css): Opt => ({
    grid: { left: 8, right: 14, top: 26, bottom: zoom ? 52 : 6, containLabel: true },
    tooltip: { ...tip(c), trigger: "axis", axisPointer: { type: "line", lineStyle: { color: c("muted") } },
      formatter: (ps: { dataIndex: number }[]) => {
        const i = ps[0]?.dataIndex;
        if (i === undefined) return "";
        const rows = series.filter((s) => s.data[i] != null).map((s) => line(c(s.color), s.name, f(s.data[i]!)));
        if (band && band.lo[i] != null) rows.push(line(c("fc"), "Intervalo del 80%", `${f(band.lo[i]!)} a ${f(band.hi[i]!)}`));
        return `<div style="margin-bottom:4px">${[day(dates[i], true), ...marks.filter((m) => m.date === dates[i]).map((m) => esc(m.name))].join(", ")}</div>${rows.join("")}`;
      } },
    xAxis: { type: "category", data: dates, boundaryGap: false, ...axis(c), axisLabel: { ...axis(c).axisLabel, formatter: (v: string) => day(v), hideOverlap: true } },
    yAxis: { type: "value", scale: unit === "money", ...axis(c), axisLine: { show: false }, splitLine: { lineStyle: { color: c("line"), opacity: 0.55 } }, axisLabel: { ...axis(c).axisLabel, formatter: (v: number) => unit === "money" ? compact(v) : num(v) } },
    dataZoom: zoom ? [{ type: "inside", zoomOnMouseWheel: "ctrl" }, { type: "slider", height: 20, bottom: 8, moveHandleSize: 0, handleStyle: { color: c("panel"), borderColor: c("muted") }, selectedDataBackground: { lineStyle: { color: c("real") }, areaStyle: { opacity: 0 } }, borderColor: c("line"), fillerColor: `${c("muted")}26`, dataBackground: { lineStyle: { color: c("muted") }, areaStyle: { opacity: 0 } }, textStyle: { color: c("muted") }, labelFormatter: (_: number, v: string) => day(v) }] : undefined,
    series: [
      ...(band ? [
        { type: "line", stack: "band", data: band.lo, lineStyle: { opacity: 0 }, symbol: "none", silent: true, stackStrategy: "all" },
        { type: "line", stack: "band", data: band.hi.map((v, i) => v == null || band.lo[i] == null ? null : v - band.lo[i]!), lineStyle: { opacity: 0 }, areaStyle: { color: c("fc"), opacity: 0.2 }, symbol: "none", silent: true, stackStrategy: "all" }] : []),
      ...series.map((s, k) => ({
        type: "line", name: s.name, data: s.data, symbol: "none", lineStyle: { color: c(s.color), width: s.width ?? 2.5, type: s.dash ? [2, 4] : s.color === "fc" ? [7, 4] : "solid" }, itemStyle: { color: c(s.color) }, emphasis: { disabled: true },
        markLine: k === 0 && today ? { silent: true, symbol: "none", data: [{ xAxis: today }], lineStyle: { color: c("ink"), type: "solid", width: 1.5 }, label: { formatter: "Último dato", color: c("ink"), position: "end", fontSize: 12 } } : undefined,
        markPoint: k === series.length - 1 && marks.length ? { silent: true, symbolSize: 0, label: { color: c("ink"), fontSize: 12, position: "bottom", formatter: (p: { name: string }) => p.name },
          data: marks.filter((m) => s.data[dates.indexOf(m.date)] != null).map((m) => ({ name: m.name, coord: [m.date, s.data[dates.indexOf(m.date)]] })) } : undefined,
      })),
    ],
  });
}

export function bars({ names, values, color = "real", unit = "money", extra }: { names: string[]; values: (number | null)[]; color?: string | string[]; unit?: "money" | "units" | "pct"; extra?: (i: number) => [string, string][] }) {
  const f = (v: number) => unit === "money" ? money(v) : unit === "pct" ? `${num(v, 1)}%` : num(v);
  return (c: Css): Opt => ({
    grid: { left: 8, right: 64, top: 4, bottom: 4, containLabel: true },
    tooltip: { ...tip(c), trigger: "item", formatter: (p: { dataIndex: number; value: number }) => `<div>${esc(names[p.dataIndex])}</div>${line(c(Array.isArray(color) ? color[p.dataIndex] : color), "Valor", f(p.value))}${(extra?.(p.dataIndex) ?? []).map(([k, v]) => line("transparent", k, v)).join("")}` },
    xAxis: { type: "value", show: false },
    yAxis: { type: "category", inverse: true, data: names, ...axis(c), axisLabel: { ...axis(c).axisLabel, color: c("ink"), width: 150, overflow: "truncate" } },
    series: [{ type: "bar", data: values.map((v, i) => ({ value: v, itemStyle: { color: c(Array.isArray(color) ? color[i] : color) } })), barMaxWidth: 18, barCategoryGap: "35%", itemStyle: { borderRadius: [0, 4, 4, 0] },
      label: { show: true, position: "right", color: c("ink"), formatter: (p: { value: number }) => unit === "money" ? compact(p.value) : f(p.value) } }],
  });
}

export function columns({ names, values, color = "real", unit = "money" }: { names: string[]; values: number[]; color?: string; unit?: "money" | "units" }) {
  const f = (v: number) => unit === "money" ? money(v) : num(v, 1);
  return (c: Css): Opt => ({
    grid: { left: 8, right: 8, top: 12, bottom: 4, containLabel: true },
    tooltip: { ...tip(c), trigger: "axis", axisPointer: { type: "shadow" }, formatter: (p: { dataIndex: number; value: number }[]) => `${esc(names[p[0].dataIndex])}${line(c(color), "Valor", f(p[0].value))}` },
    xAxis: { type: "category", data: names, ...axis(c) },
    yAxis: { type: "value", ...axis(c), axisLine: { show: false }, splitLine: { lineStyle: { color: c("line"), opacity: 0.55 } }, axisLabel: { ...axis(c).axisLabel, formatter: (v: number) => unit === "money" ? compact(v) : num(v) } },
    series: [{ type: "bar", data: values, barMaxWidth: 26, itemStyle: { color: c(color), borderRadius: [4, 4, 0, 0] } }],
  });
}

export function heat({ xs, ys, cells, unit = "money" }: { xs: string[]; ys: string[]; cells: [number, number, number][]; unit?: "money" | "units" }) {
  const f = (v: number) => unit === "money" ? money(v) : num(v, 1);
  return (c: Css): Opt => ({
    grid: { left: 8, right: 8, top: 4, bottom: 48, containLabel: true },
    tooltip: { ...tip(c), formatter: (p: { value: [number, number, number] }) => `${esc(ys[p.value[1]])}, ${esc(xs[p.value[0]])}${line(c("seq-hi"), "Promedio", f(p.value[2]))}` },
    xAxis: { type: "category", data: xs, ...axis(c) }, yAxis: { type: "category", data: ys, inverse: true, ...axis(c) },
    visualMap: { min: 0, max: Math.max(1, ...cells.map((x) => x[2])), orient: "horizontal", left: "center", bottom: 0, itemHeight: 140, itemWidth: 10, textStyle: { color: c("muted") }, inRange: { color: [c("seq-lo"), c("seq-hi")] }, formatter: (v: number) => unit === "money" ? compact(v) : num(v) },
    series: [{ type: "heatmap", data: cells, itemStyle: { borderColor: c("panel"), borderWidth: 2, borderRadius: 2 } }],
  });
}
