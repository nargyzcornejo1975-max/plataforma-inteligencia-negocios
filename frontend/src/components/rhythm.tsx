"use client";
import { useState } from "react";
import { compact, money, num } from "@/lib/format";
import { useTheme } from "./chart";
import { Change, cx } from "./ui";

export type Day = { date: string; v: number; fc: boolean; event?: string };
const DAYS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"], MONTHS = "ene feb mar abr may jun jul ago sep oct nov dic".split(" ");
const weekday = (s: string) => (new Date(`${s}T12:00`).getDay() + 6) % 7;

/** Calendario de ventas: el tono indica cuánto se vende; cuadrado = vendido, redondo = pronóstico. */
export function DayCalendar({ days }: { days: Day[] }) {
  const cut = useTheme() === "light" ? 0.5 : 0.3, [tip, setTip] = useState<{ x: number; y: number; t: string } | null>(null);
  if (!days.length) return null;
  // La escala omite los dos días más bajos: un feriado cerrado aplanaría a todos los demás.
  const v = days.map((d) => d.v).sort((a, b) => a - b), lo = v[Math.min(2, v.length - 1)], span = v[v.length - 1] - lo || 1, off = weekday(days[0].date);
  const cols = Math.ceil((days.length + off) / 7), heads = days.flatMap((d, i) => (i === 0 || d.date.endsWith("-01") ? [{ c: Math.floor((i + off) / 7), t: MONTHS[+d.date.slice(5, 7) - 1] }] : []));
  const text = (d: Day) => `${DAYS[weekday(d.date)]} ${+d.date.slice(8)} ${MONTHS[+d.date.slice(5, 7) - 1]}${d.event ? `, ${d.event}` : ""}: ${money(d.v)} ${d.fc ? "de pronóstico" : "vendidos"}`;
  return (
    <div role="img" aria-label="Calendario de ventas diarias y pronóstico: el tono indica cuánto se vende. La vista de tabla muestra las cifras." className="relative grid gap-[3px] text-[11px] sm:text-xs"
      style={{ gridTemplateColumns: `30px repeat(${cols}, minmax(0, 1fr))` }} onPointerLeave={() => setTip(null)}>
      {heads.filter((h, i) => !heads[i + 1] || heads[i + 1].c - h.c > 1).map((h) => <span key={h.c} className="font-semibold" style={{ gridColumn: h.c + 2, gridRow: 1 }}>{h.t}</span>)}
      {DAYS.map((d, i) => <span key={d} className="self-center text-muted" style={{ gridColumn: 1, gridRow: i + 2 }}>{d.slice(0, 3)}</span>)}
      {days.map((d, i) => { const t = Math.max(0, (d.v - lo) / span), k = i + off; return (
        <span key={d.date} onPointerMove={(e) => setTip({ x: Math.min(innerWidth - 150, Math.max(150, e.clientX)), y: e.clientY, t: text(d) })}
          className={cx("grid h-6 place-items-center font-semibold hover:outline-2 hover:outline-offset-1 hover:outline-ink sm:h-11", d.fc ? "rounded-full" : "rounded-[5px]")}
          style={{ gridColumn: Math.floor(k / 7) + 2, gridRow: (k % 7) + 2, background: `color-mix(in srgb, var(--seq-hi) ${Math.round(t * 100)}%, var(--seq-lo))`, color: t > cut ? "var(--panel)" : "var(--ink)" }}>{+d.date.slice(8)}</span>); })}
      {tip && <span className="pointer-events-none fixed z-50 -translate-x-1/2 -translate-y-[140%] whitespace-nowrap rounded-[8px] bg-ink px-3 py-1.5 text-[13px] font-semibold text-canvas" style={{ left: tip.x, top: tip.y }}>{tip.t}</span>}
    </div>
  );
}

export const CalendarKey = () => (
  <ul className="flex flex-wrap items-center gap-x-4 gap-y-1 text-[13px] text-muted">
    <li className="flex items-center gap-1.5"><span aria-hidden className="size-3 rounded-[3px] bg-[var(--seq-hi)]" />Vendido</li>
    <li className="flex items-center gap-1.5"><span aria-hidden className="size-3 rounded-full bg-[var(--seq-hi)]" />Pronóstico</li>
    <li className="flex items-center gap-1.5">Menos<span aria-hidden className="h-3 w-16 rounded-[3px]" style={{ background: "linear-gradient(90deg, var(--seq-lo), var(--seq-hi))" }} />Más</li>
  </ul>
);

/** Venta promedio por día de la semana con las últimas seis semanas observadas. */
export function BestDay({ history, one }: { history: { period: string; net_sales: number }[]; one: boolean }) {
  const last = history.slice(-42), avg = DAYS.map((_, i) => { const x = last.filter((h) => weekday(h.period) === i); return x.length ? x.reduce((s, h) => s + h.net_sales, 0) / x.length : 0; });
  const max = Math.max(...avg), best = avg.indexOf(max);
  if (last.length < 14 || max <= 0) return <p className="text-muted">Aún no hay suficientes días para comparar la semana.</p>;
  return (
    <div>
      <h2>El {DAYS[best]} es {one ? "su" : "el"} mejor día</h2><p className="text-[13px] text-muted">Venta promedio, últimas 6 semanas</p>
      <ul className="mt-3 flex h-44 items-end gap-1.5">{avg.map((v, i) => (
        <li key={DAYS[i]} title={`${DAYS[i]}: ${money(v)} en promedio`} className="flex h-full min-w-0 flex-1 flex-col justify-end text-center text-[11px] tracking-tight">
          <span className="font-semibold">{compact(v)}</span><span aria-hidden className="mt-1 rounded-[6px] bg-[var(--real)]" style={{ height: `${(74 * v) / max}%`, opacity: i === best ? 1 : 0.5 }} />
          <span className="mt-1 text-muted">{DAYS[i].slice(0, 3)}</span></li>))}</ul>
    </div>
  );
}

/** Productos con mayor demanda prevista, en barras comparables. */
export function Ranking({ rows }: { rows: { id: number; name: string; units: number; trend_pct: number | null }[] }) {
  const max = Math.max(1, ...rows.map((r) => r.units));
  return <ol className="space-y-5">{rows.map((r) => (
    <li key={r.id} className="grid grid-cols-[minmax(0,1fr)_auto_64px] items-baseline gap-x-3"><span className="truncate">{r.name}</span><b>{num(r.units)}</b><span className="text-right text-[13px]"><Change v={r.trend_pct} /></span>
      <span aria-hidden className="col-span-3 mt-1 h-2 rounded-full bg-[var(--track)]"><span className="block h-full rounded-full bg-[var(--fc)]" style={{ width: `${(100 * r.units) / max}%` }} /></span></li>))}</ol>;
}
