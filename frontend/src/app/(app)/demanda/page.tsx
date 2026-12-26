"use client";
import { useCallback, useState } from "react";
import { Chart, heat, timeline } from "@/components/chart";
import { useApp, useData } from "@/components/shell";
import { Change, DataTable, Empty, Figure, Figures, Legend, Load, Page, Panel, Tabs, Tag, type Tone } from "@/components/ui";
import { ALGO, day, money, num } from "@/lib/format";

type R = { id: number; sku: string; name: string; category: string; units: number; revenue: number; trend_pct: number | null; growth_year_pct: number | null; pattern: string; abc: string; stockout_days: number; lost_units: number };
type D = { run: { algorithm: string; version: number; origin_date: string } | null; rows: R[] };
type Det = { history: { date: string; actual: number; stockout: boolean }[]; forecast: { date: string; predicted: number; lower: number | null; upper: number | null }[] };
const PAT: Record<string, [Tone, string]> = { creciente: ["good", "Creciente"], decreciente: ["bad", "Decreciente"], estable: ["muted", "Estable"], intermitente: ["warn", "Intermitente"], temporada: ["fc", "De temporada"] };

export default function Demand() {
  const [h, setH] = useState(30), [sel, setSel] = useState<number | null>(null);
  const q = useData<D>("/forecasts/demand", { horizon: h }, { dates: false });
  return (
    <Page title="Demanda" note={q.data?.run ? `${ALGO[q.data.run.algorithm]}, versión ${q.data.run.version}, con datos hasta el ${day(q.data.run.origin_date, true)}.` : undefined}
      actions={<Tabs label="Horizonte" value={h} onChange={setH} options={[[1, "1 día"], [7, "7"], [30, "30"], [90, "90 días"]]} />}>
      <Load q={q} h={500}>{(d) => !d.run ? <Empty title="Aún no hay pronósticos de demanda">Entrene los modelos en el módulo Modelos.</Empty> : <div className="space-y-4">
        <Figures>
          <Figure kind="fc" label={h === 1 ? "Unidades mañana" : `Unidades en ${h} días`} value={num(d.rows.reduce((s, r) => s + r.units, 0))} />
          <Figure label="Productos en crecimiento" value={num(d.rows.filter((r) => r.pattern === "creciente").length)} note="Más de 8% sobre el año anterior" />
          <Figure label="Productos a la baja" value={num(d.rows.filter((r) => r.pattern === "decreciente").length)} note="Más de 8% bajo el año anterior" />
          <Figure label="Ventas perdidas estimadas" value={`${num(d.rows.reduce((s, r) => s + r.lost_units, 0))} u.`} note="Por agotados, últimos 28 días" />
        </Figures>
        <Panel title="Productos por demanda prevista" note="Seleccione un producto para ver su pronóstico. Clase A: concentra el primer 70% de las unidades; B, hasta 90%; C, el resto.">
          <DataTable search name="demanda" rows={d.rows} size={12} onRow={(r) => setSel(r.id)} cols={[
            { key: "n", label: "Producto", value: (r) => r.name }, { key: "c", label: "Categoría", value: (r) => r.category }, { key: "k", label: "Clase", value: (r) => r.abc },
            { key: "u", label: "Unidades previstas", right: true, value: (r) => r.units, render: (r) => num(r.units, h === 1 ? 1 : 0) }, { key: "r", label: "Ingreso previsto", right: true, value: (r) => r.revenue, render: (r) => money(r.revenue) },
            { key: "t", label: "Próximos 28 días contra últimos 28", right: true, value: (r) => r.trend_pct, render: (r) => <Change v={r.trend_pct} /> }, { key: "g", label: "Variación anual", right: true, value: (r) => r.growth_year_pct, render: (r) => <Change v={r.growth_year_pct} /> },
            { key: "p", label: "Patrón", value: (r) => PAT[r.pattern][1], render: (r) => <Tag tone={PAT[r.pattern][0]}>{PAT[r.pattern][1]}</Tag> }, { key: "s", label: "Días con agotado", right: true, value: (r) => r.stockout_days }]} /></Panel>
        <Detail id={sel ?? d.rows[0]?.id} name={d.rows.find((r) => r.id === (sel ?? d.rows[0]?.id))?.name ?? ""} h={h} /></div>}</Load>
    </Page>
  );
}

function Detail({ id, name, h }: { id: number; name: string; h: number }) {
  const a = useApp(), q = useData<Det>(`/forecasts/demand/${id}`, { horizon: Math.max(h, 28), product_ids: [], category_ids: [] }, { dates: false, enabled: !!id });
  const one = a.f.branch_ids.length === 1;
  return <Panel title={name} note={one ? "Banda: intervalo del 80%." : "Seleccione una sola sucursal para ver el intervalo del 80%."} aside={<Legend items={[["var(--real)", "Vendido"], ["var(--fc)", "Demanda prevista"]]} />}>
    <Load q={q} h={520}>{(d) => <Plots d={d} />}</Load></Panel>;
}
function Plots({ d }: { d: Det }) {
  const hs = d.history, fs = d.forecast, pad = hs.map(() => null);
  const build = useCallback(timeline({ unit: "units", today: hs.at(-1)?.date, dates: [...hs, ...fs].map((r) => r.date), band: fs.some((r) => r.lower != null) ? { lo: [...pad, ...fs.map((r) => r.lower)], hi: [...pad, ...fs.map((r) => r.upper)] } : undefined,
    series: [{ name: "Vendido", color: "real", data: [...hs.map((r) => r.actual), ...fs.map(() => null)] }, { name: "Demanda prevista", color: "fc", data: [...pad, ...fs.map((r) => r.predicted)] }] }), [d]);
  const mon = (s: string) => { const x = new Date(`${s}T12:00:00`); x.setDate(x.getDate() - ((x.getDay() + 6) % 7)); return x.toISOString().slice(0, 10); };
  const wk = [...new Set(fs.map((r) => mon(r.date)))];
  const cal = useCallback(heat({ unit: "units", xs: ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"], ys: wk.map((w) => `Semana del ${day(w)}`), cells: fs.map((r) => [(new Date(`${r.date}T12:00:00`).getDay() + 6) % 7, wk.indexOf(mon(r.date)), r.predicted]) }), [d]);
  return <><Chart build={build} h={270} label="Unidades vendidas y demanda prevista" /><h2 className="mb-2 mt-5">Calendario de demanda prevista</h2><Chart build={cal} h={70 + 34 * wk.length} label="Calendario de demanda prevista por día" /></>;
}
