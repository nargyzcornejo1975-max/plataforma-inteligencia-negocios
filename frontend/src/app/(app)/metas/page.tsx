"use client";
import { useCallback, useState } from "react";
import { Chart, timeline } from "@/components/chart";
import { CloseRail, type Goal } from "@/components/goals";
import { useData } from "@/components/shell";
import { DataTable, Empty, Figure, Figures, Legend, Load, Page, Panel, RISK, Tabs, Tag } from "@/components/ui";
import { money, month, num, pct } from "@/lib/format";

type D = { run: { origin_date: string } | null; month: string; months: string[]; rows: Goal[]; total: Goal; daily: { date: string; value: number; kind: "real" | "forecast" }[] };

export default function Goals() {
  const [m, setM] = useState<string | null>(null);
  const q = useData<D>("/forecasts/targets", { month: m }, { dates: false });
  return (
    <Page title="Metas" note="Cierre proyectado = ventas acumuladas + ventas pronosticadas de los días restantes."
      actions={q.data?.months && <Tabs label="Mes" value={q.data.month} onChange={setM} options={q.data.months.map((x) => [x, month(x)])} />}>
      <Load q={q} h={500}>{(d) => d.run ? <View d={d} /> : <Empty title="Aún no hay proyecciones">Entrene los modelos en el módulo Modelos. La proyección de metas usa sus pronósticos.</Empty>}</Load>
    </Page>
  );
}

function View({ d }: { d: D }) {
  const t = d.total, over = (t.gap ?? 0) >= 0;
  const build = useCallback(burn(d), [d]);
  return (
    <div className="space-y-4">
      <Figures>
        <Figure label="Meta" value={money(t.target)} />
        <Figure kind="real" label="Vendido" value={money(t.actual)} note={`${pct(t.attainment_pct)} de la meta`} />
        <Figure kind="fc" label="Cierre proyectado" value={money(t.projected_close)} note={`${pct(t.projected_attainment_pct)} de la meta`} />
        <Figure kind="fc" label={over ? "Excedente previsto" : "Déficit previsto"} value={money(t.gap == null ? null : Math.abs(t.gap))} />
        <Figure label="Venta diaria requerida" value={money(t.required_daily)} note={`Pronóstico: ${money(t.forecast_daily)} en ${num(t.days_left)} días`} />
        <Figure kind="fc" label="Probabilidad de cumplir" value={t.probability == null ? "–" : pct(100 * t.probability, 0)} note={t.probability == null ? "Solo se calcula para una sucursal o para toda la empresa" : `${t.samples} trayectorias de error`} />
      </Figures>
      <Panel title="Proyección por sucursal" aside={<Legend items={[["var(--real)", "Vendido", "bar"], ["var(--fc)", "Por vender, pronóstico", "bar"], ["var(--ink)", "Meta e intervalo del 80%", "line"]]} />}><CloseRail rows={d.rows} total={null} /></Panel>
      <Panel title="Avance acumulado del mes" aside={<Legend items={[["var(--real)", "Vendido"], ["var(--fc)", "Proyectado"], ["var(--muted)", "Ritmo lineal de la meta", "dot"]]} />}
        note="El ritmo lineal reparte la meta por igual entre los días; no considera que unos días venden más que otros."><Chart build={build} h={300} label="Ventas acumuladas del mes frente al ritmo de la meta" /></Panel>
      <Panel title="Detalle por sucursal"><DataTable name="metas" rows={d.rows} cols={[
        { key: "b", label: "Sucursal", value: (r) => r.branch }, { key: "t", label: "Meta", right: true, value: (r) => r.target, render: (r) => money(r.target) },
        { key: "a", label: "Vendido", right: true, value: (r) => r.actual, render: (r) => money(r.actual) }, { key: "p", label: "Cierre proyectado", right: true, value: (r) => r.projected_close, render: (r) => money(r.projected_close) },
        { key: "c", label: "Cumplimiento proyectado", right: true, value: (r) => r.projected_attainment_pct, render: (r) => pct(r.projected_attainment_pct) }, { key: "g", label: "Diferencia", right: true, value: (r) => r.gap, render: (r) => money(r.gap) },
        { key: "r", label: "Diaria requerida", right: true, value: (r) => r.required_daily, render: (r) => money(r.required_daily) }, { key: "f", label: "Diaria pronosticada", right: true, value: (r) => r.forecast_daily, render: (r) => money(r.forecast_daily) },
        { key: "x", label: "Riesgo", value: (r) => RISK[r.risk][1], render: (r) => <Tag tone={RISK[r.risk][0]}>{RISK[r.risk][1]}</Tag> }]} /></Panel>
    </div>
  );
}

function burn(d: D) {
  let s = 0;
  const cum = d.daily.map((x) => (s += x.value)), k = d.daily.findLastIndex((x) => x.kind === "real"), n = d.daily.length, t = d.total.target;
  return timeline({ dates: d.daily.map((x) => x.date), today: k >= 0 ? d.daily[k].date : undefined, series: [
    { name: "Vendido", color: "real", data: cum.map((v, i) => (i <= k ? v : null)) }, { name: "Proyectado", color: "fc", data: cum.map((v, i) => (i >= k ? v : null)) },
    { name: "Ritmo de la meta", color: "muted", dash: true, width: 1.5, data: cum.map((_, i) => (t ? (t * (i + 1)) / n : null)) }] });
}
