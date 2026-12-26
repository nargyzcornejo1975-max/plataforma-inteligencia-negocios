"use client";
import { money, pct } from "@/lib/format";
import { RISK, Tag } from "./ui";

export type Goal = {
  branch_id: number | null; branch: string | null; actual: number; forecast_remaining: number; projected_close: number; close_lower: number | null; close_upper: number | null;
  target: number | null; probability: number | null; samples: number; attainment_pct: number | null; projected_attainment_pct: number | null; gap: number | null;
  days_left: number; required_daily: number | null; forecast_daily: number | null; risk: string;
};

/** Riel de cierre: lo vendido, lo que falta según el pronóstico, su intervalo y la meta, en una sola escala por fila. */
export function CloseRail({ rows, total }: { rows: Goal[]; total: Goal | null }) {
  return <ul className="space-y-4">{[...(total ? [{ ...total, branch: "Todas las sucursales" }] : []), ...rows].map((r) => <Row key={r.branch_id ?? "t"} r={r} strong={r.branch_id === null} />)}</ul>;
}

function Row({ r, strong }: { r: Goal; strong: boolean }) {
  const max = Math.max(r.target ?? 0, r.close_upper ?? 0, r.projected_close) * 1.03 || 1, w = (v: number) => `${(100 * v) / max}%`, [tone, risk] = RISK[r.risk];
  return (
    <li>
      <div className="mb-1 flex flex-wrap items-baseline justify-between gap-x-4">
        <span className={strong ? "font-semibold" : "font-medium"}>{r.branch?.replace(/^Sucursal /, "")}</span>
        <span className="flex flex-wrap items-baseline gap-x-4"><span>Cierre <b className="text-fc">{money(r.projected_close)}</b></span><span>{pct(r.projected_attainment_pct)} de la meta</span>
          {r.gap != null && <span className="text-muted">{r.gap < 0 ? "Faltarían" : "Sobrarían"} {money(Math.abs(r.gap))}</span>}
          {r.probability != null && <span className="text-muted" title={`Calculada con ${r.samples} trayectorias de error del backtest`}>{pct(100 * r.probability, 0)} de probabilidad</span>}
          <Tag tone={tone}>{risk}</Tag></span>
      </div>
      <div className={`relative ${strong ? "h-6" : "h-4"} rounded-[3px] bg-raised`} role="img"
        aria-label={`${r.branch}: vendido ${money(r.actual)}, pronosticado ${money(r.forecast_remaining)}, meta ${money(r.target)}`}>
        <div className="absolute inset-y-0 left-0 rounded-l-[3px] bg-[var(--real)]" style={{ width: w(r.actual) }} />
        <div className="absolute inset-y-0 rounded-r-[3px] border-l-2 border-panel bg-[var(--fc)]" style={{ left: w(r.actual), width: w(r.forecast_remaining) }} />
        {r.close_lower != null && r.close_upper != null && <div title={`Intervalo del 80%: ${money(r.close_lower)} a ${money(r.close_upper)}`} className="absolute top-1/2 h-2 -translate-y-1/2 border-x-2 border-ink before:absolute before:inset-x-0 before:top-1/2 before:h-0.5 before:-translate-y-1/2 before:bg-ink" style={{ left: w(r.close_lower), width: w(r.close_upper - r.close_lower) }} />}
        {r.target != null && <div title={`Meta: ${money(r.target)}`} className="absolute -inset-y-1.5 w-[3px] -translate-x-1/2 rounded-full bg-ink ring-2 ring-panel" style={{ left: w(r.target) }} />}
      </div>
    </li>
  );
}

const more = (r: Goal) => [`Cierre proyectado ${money(r.projected_close)}`, r.close_lower != null && `intervalo del 80%: ${money(r.close_lower)} a ${money(r.close_upper)}`,
  r.probability != null && `${pct(100 * r.probability, 0)} de probabilidad de alcanzar la meta`].filter(Boolean).join("; ");

/** Avance hacia la meta: vendido y por vender en una barra; el extremo derecho es la meta. */
export function GoalBar({ r, small }: { r: Goal; small?: boolean }) {
  const base = r.target || 1, sold = Math.min(100, (100 * r.actual) / base), fc = Math.min(100 - sold, (100 * r.forecast_remaining) / base);
  return (
    <div title={more(r)}>
      <p className={small ? "fig mt-3 !text-2xl" : "fig fig-lg"}>{pct(r.projected_attainment_pct)}</p>
      <div className="mt-2 flex h-3 gap-0.5 overflow-hidden rounded-full bg-[var(--track)]" role="img" aria-label={`Vendido ${money(r.actual)}, por vender ${money(r.forecast_remaining)}, meta ${money(r.target)}. ${more(r)}`}>
        <span className="bg-[var(--real)]" style={{ width: `${sold}%` }} /><span className="bg-[var(--fc)]" style={{ width: `${fc}%` }} />
      </div>
    </div>
  );
}

/** Una ficha por sucursal; con muchas sucursales el riel es más legible. */
export function BranchTiles({ rows }: { rows: Goal[] }) {
  return <ul className="grid gap-2.5 sm:grid-cols-2 xl:grid-cols-4">{rows.map((r) => (
    <li key={r.branch_id} className="min-w-0 rounded-md bg-panel p-5">
      <div className="flex flex-wrap items-center justify-between gap-2"><h2>{r.branch?.replace(/^Sucursal /, "")}</h2><Tag tone={RISK[r.risk][0]}>{RISK[r.risk][1]}</Tag></div>
      {r.target == null ? <p className="mt-3 text-muted">Sin meta definida. Cierre proyectado {money(r.projected_close)}.</p> : <>
        <GoalBar r={r} small />
        <p className="mt-2.5 text-[13px] text-muted">{(r.gap ?? 0) < 0 ? "Faltarían" : "Sobrarían"} {money(Math.abs(r.gap ?? 0))}{r.probability != null && `, ${pct(100 * r.probability, 0)} de probabilidad`}</p></>}
    </li>))}</ul>;
}
