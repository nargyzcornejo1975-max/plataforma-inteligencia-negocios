"use client";
import Link from "next/link";
import { useSearchParams } from "next/navigation";
import { useMemo } from "react";
import { BranchTiles, CloseRail, GoalBar, type Goal } from "@/components/goals";
import { BestDay, CalendarKey, DayCalendar, Ranking, type Day } from "@/components/rhythm";
import { useApp, useData } from "@/components/shell";
import { Change, Empty, Legend, Load, Page, Panel, PRIORITY, RISK, Tag } from "@/components/ui";
import { money, month, pct } from "@/lib/format";

type Cmp = { current: { net_sales: number }; change_pct: { net_sales: number | null } };
type D = {
  as_of: string | null; day: Cmp; month: Cmp; goals: { month: string; rows: Goal[]; total: Goal | null };
  history: { period: string; net_sales: number }[]; forecast: { date: string; predicted: number; lower: number | null; upper: number | null }[]; forecast_run: { algorithm: string; version: number } | null;
  margin: { gross_margin: number; gross_margin_pct: number | null } | null; tomorrow: number; next7: number; next30: number; top_products: { id: number; name: string; units: number; trend_pct: number | null; revenue: number }[];
  alerts: { id: number; priority: string; reason: string; impact_amount: number | null }[]; alert_counts: Record<string, number>; events: { date: string; name: string }[];
};

export default function Command() {
  const q = useData<D>("/dashboard", {}, { dates: false }), a = useApp();
  if (q.data?.as_of) return <div className={q.isPlaceholderData ? "opacity-60" : undefined}><View d={q.data} /></div>;
  return <Page title="Centro de mando"><Load q={q} h={520}>{() => <Empty title="Aún no hay ventas cargadas">{a.can("data.import") ? "Importe un archivo de ventas diarias en el módulo Datos para empezar." : "Pida a la administración que cargue las ventas."}</Empty>}</Load></Page>;
}

/** El título da la noticia del mes. Las metas son por sucursal: con filtro de producto solo se habla de ventas. */
function headline(d: D, filtered: boolean) {
  const m = month(d.goals.month).split(" ")[0], name = m[0].toUpperCase() + m.slice(1), ch = d.month.change_pct.net_sales, g = d.goals.total?.gap;
  const sales = ch == null ? `${name} lleva ${money(d.month.current.net_sales)}` : Math.abs(ch) < 0.05 ? `${name} va igual que el año pasado` : `${name} va ${pct(Math.abs(ch))} ${ch > 0 ? "arriba" : "abajo"}`;
  if (filtered || g == null) return sales;
  const up = ch == null || ch >= 0;
  return g < 0 ? `${sales}${up ? ", pero" : " y"} faltarían ${money(-g)} para la meta` : `${sales}${up ? " y" : ", pero"} alcanzaría la meta`;
}

function View({ d }: { d: D }) {
  const a = useApp(), sp = useSearchParams().toString(), to = (p: string) => (sp ? `${p}?${sp}` : p), versus = `contra ${+d.as_of!.slice(0, 4) - 1}`;
  const days = useMemo<Day[]>(() => {
    const m = new Map<string, number>(), ev = new Map(d.events.map((e) => [e.date, e.name]));
    d.forecast.forEach((r) => m.set(r.date, (m.get(r.date) ?? 0) + r.predicted));
    return [...d.history.slice(-45).map((r) => ({ date: r.period, v: r.net_sales, fc: false, event: ev.get(r.period) })), ...[...m].map(([date, v]) => ({ date, v, fc: true, event: ev.get(date) }))];
  }, [d]);
  const t = d.goals.total, rows = d.goals.rows, filtered = a.f.product_ids.length + a.f.category_ids.length > 0, fut = (v: number) => (d.forecast_run ? money(v) : "Sin modelo");
  const mes = month(d.goals.month).split(" ")[0], btn = "inline-flex min-h-9 items-center rounded-full px-4 text-sm font-semibold transition-colors", tile = "min-w-0 rounded-md bg-panel p-5 sm:p-6";
  const link = "mt-4 inline-block font-medium underline underline-offset-4 hover:text-muted", wide = "grid gap-2.5 xl:grid-cols-[minmax(0,2fr)_minmax(330px,1fr)]";
  return (
    <div className="space-y-2.5">
      <div className={t ? wide : undefined}>
        <section className={tile}>
          <div className="flex flex-wrap items-start justify-between gap-3"><p className="text-muted">Vendido en {mes}</p>
            <div className="flex flex-wrap gap-2"><Link className={`${btn} bg-raised hover:bg-line`} href={to("/metas")}>Ver metas</Link>
              <Link className={`${btn} bg-[var(--btn)] text-[var(--btn-ink)] hover:bg-[var(--btn-hover)]`} href={to("/pronostico")}>Ver pronóstico</Link></div></div>
          <p className="fig fig-xl mt-1">{money(d.month.current.net_sales)}</p>
          <h1 className="mt-3">{headline(d, filtered)}</h1>
          <p className="mt-1 text-muted">Último día con ventas: <b className="text-ink">{money(d.day.current.net_sales)}</b>{d.day.change_pct.net_sales != null && <>, <Change v={d.day.change_pct.net_sales} /> {versus}</>}</p>
        </section>
        {t && <section className="deep flex min-w-0 flex-col justify-between gap-4 rounded-md p-5 sm:p-6">
          <div className="flex flex-wrap items-start justify-between gap-2"><div><h2>{t.target ? `Meta de ${mes}` : `Cierre de ${mes}`}</h2>{t.branch && <p className="text-[13px] text-muted">{t.branch}</p>}</div><Tag tone={RISK[t.risk][0]}>{RISK[t.risk][1]}</Tag></div>
          {t.target != null && <div><GoalBar r={t} /><div className="mt-2.5"><Legend items={[["var(--real)", "Vendido", "bar"], ["var(--fc)", "Por vender, pronóstico", "bar"]]} /></div></div>}
          <dl className="flex flex-wrap gap-x-8 gap-y-2">{[["Cierre proyectado", money(t.projected_close)], ["Meta", t.target ? money(t.target) : "Sin definir"]].map(([k, v]) => <div key={k}><dt className="text-[13px] text-muted">{k}</dt><dd className="text-lg font-semibold">{v}</dd></div>)}</dl>
        </section>}
      </div>
      <div className={wide}>
        <Panel title="El ritmo de cada día" aside={<CalendarKey />}
          table={{ name: "ventas_y_pronostico", rows: days, cols: [{ key: "d", label: "Fecha", value: (r) => r.date }, { key: "k", label: "Tipo", value: (r) => (r.fc ? "Pronóstico" : "Vendido") }, { key: "v", label: "Ventas netas", right: true, value: (r) => r.v, render: (r) => money(r.v) }] }}>
          <DayCalendar days={days} />
        </Panel>
        <div className="grid gap-2.5 md:grid-cols-2 xl:grid-cols-1">
          <section className="min-w-0 rounded-md bg-raised p-5 sm:p-6"><dl className="grid grid-cols-2 gap-x-4 gap-y-3">
            {[["Mañana, pronóstico", fut(d.tomorrow)], ["Próximos 7 días", fut(d.next7)], ["Próximos 30 días", fut(d.next30)], ...(d.margin ? [["Margen bruto del mes", money(d.margin.gross_margin), `${pct(d.margin.gross_margin_pct)} de las ventas`]] : [])].map(([k, v, n]) =>
              <div key={k} className="min-w-0"><dt className="text-[13px] text-muted">{k}</dt><dd className="fig !text-[17px]">{v}</dd>{n && <dd className="text-[13px] text-muted">{n}</dd>}</div>)}</dl></section>
          <section className={tile}><BestDay history={d.history} one={a.f.branch_ids.length === 1 || a.branches.length === 1} /></section>
        </div>
      </div>
      {rows.length > 1 && (rows.length <= 8 ? <BranchTiles rows={rows} /> : <Panel title={`Cierre de ${mes} por sucursal`}><CloseRail rows={rows} total={null} /></Panel>)}
      {filtered && t && <p className="px-1 text-[13px] text-muted">Las metas no consideran los filtros de producto y categoría.</p>}
      <div className="grid gap-2.5 xl:grid-cols-2">
        <Panel title="Lo que más pedirán" note="Unidades de los próximos 7 días. Variación: próximos 28 días contra los últimos 28.">
          {d.top_products.length ? <Ranking rows={d.top_products} /> : <p className="text-muted">Sin pronóstico de demanda.</p>}
          <Link className={link} href={to("/demanda")}>Ver demanda por producto</Link>
        </Panel>
        <Panel title="Por atender" note={Object.entries(d.alert_counts).map(([k, n]) => `${n} de prioridad ${PRIORITY[k][1].toLowerCase()}`).join(", ") || undefined}>
          {d.alerts.length ? <ul>{d.alerts.map((x) => <li key={x.id} className="border-b border-line/60 py-2.5 first:pt-0 last:border-0"><div className="flex items-baseline justify-between gap-4"><Tag tone={PRIORITY[x.priority][0]}>{PRIORITY[x.priority][1]}</Tag>
            {x.impact_amount != null && <span><span className="text-[13px] text-muted">Impacto estimado </span><b>{money(x.impact_amount)}</b></span>}</div><p className="mt-0.5 text-muted">{x.reason}</p></li>)}</ul> : <p className="text-muted">No hay alertas activas para estas sucursales.</p>}
          <Link className={link} href={to("/alertas")}>Ver todas las alertas</Link>
        </Panel>
      </div>
    </div>
  );
}
