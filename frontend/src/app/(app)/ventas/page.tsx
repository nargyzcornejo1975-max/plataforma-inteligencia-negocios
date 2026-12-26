"use client";
import { useCallback, useState } from "react";
import { bars, Chart, columns, heat, timeline } from "@/components/chart";
import { useApp, useData } from "@/components/shell";
import { Button, Change, DataTable, Empty, Figure, Figures, Load, Page, Pager, Panel, Tabs, cx } from "@/components/ui";
import { day, money, num, pct } from "@/lib/format";

type S = { net_sales: number; gross_sales: number; discounts: number; returns: number; units: number; transactions: number; avg_ticket: number | null };
type Cmp = { current: S; previous: S | null; previous_from: string; previous_to: string; change_pct: Record<keyof S, number | null> };
type P = { period: string; net_sales: number; units: number };
type B = { id: number; name: string; net_sales: number; units: number; share_pct?: number; growth_year_pct?: number | null; transactions?: number };
type Dim = "branch" | "category" | "product" | "region";
const WD = ["Lun", "Mar", "Mié", "Jue", "Vie", "Sáb", "Dom"];

export default function Sales() {
  const [mode, setMode] = useState<"year" | "previous">("year"), [grain, setGrain] = useState<"daily" | "weekly" | "monthly">("daily"), [by, setBy] = useState<Dim>("branch");
  const sum = useData<Cmp>("/sales/summary", { compare: mode }), series = useData<P[]>(`/sales/${grain}`), dim = useData<B[]>("/sales/breakdown", { by });
  const note = mode === "year" ? "contra el año anterior" : "contra el periodo previo";
  return (
    <Page title="Ventas" note="Ventas netas: brutas menos descuentos y devoluciones, sin impuestos."
      actions={<Tabs label="Comparar" value={mode} onChange={setMode} options={[["year", "Año anterior"], ["previous", "Periodo previo"]]} />}>
      <Load q={sum} h={100}>{(d) => <Figures>
        <Figure kind="real" label="Ventas netas" value={money(d.current.net_sales)} change={d.change_pct.net_sales} changeNote={note} />
        <Figure kind="real" label="Transacciones" value={num(d.current.transactions)} change={d.change_pct.transactions} changeNote={note} />
        <Figure kind="real" label="Ticket promedio" value={money(d.current.avg_ticket, 2)} change={d.change_pct.avg_ticket} changeNote={note} />
        <Figure kind="real" label="Unidades" value={num(d.current.units)} change={d.change_pct.units} changeNote={note} />
        <Figure kind="real" label="Descuentos" value={money(d.current.discounts)} note={`${pct(d.current.gross_sales ? (100 * d.current.discounts) / d.current.gross_sales : null)} de la venta bruta`} />
      </Figures>}</Load>
      <Panel<P> title="Evolución" aside={<Tabs label="Agrupar" value={grain} onChange={setGrain} options={[["daily", "Día"], ["weekly", "Semana"], ["monthly", "Mes"]]} />}
        note={grain === "daily" ? undefined : "La primera y la última agrupación pueden estar incompletas según el periodo elegido."}
        table={series.data && { name: "ventas", rows: series.data, cols: [{ key: "p", label: "Periodo", value: (r) => r.period }, { key: "n", label: "Ventas netas", right: true, value: (r) => r.net_sales, render: (r) => money(r.net_sales) }, { key: "u", label: "Unidades", right: true, value: (r) => r.units, render: (r) => num(r.units) }] }}>
        <Load q={series} h={300}>{(d) => d.length ? <Trend d={d} /> : <Empty title="Sin ventas en este periodo">Amplíe las fechas o quite filtros.</Empty>}</Load>
      </Panel>
      <div className="grid gap-4 xl:grid-cols-2">
        <Panel<B> title="Composición" note="Seleccione una barra para filtrar toda la página." aside={<Tabs label="Dimensión" value={by} onChange={setBy} options={[["branch", "Sucursal"], ["region", "Región"], ["category", "Categoría"], ["product", "Producto"]]} />}
          table={dim.data && { name: `ventas_por_${by}`, rows: dim.data, cols: [{ key: "n", label: "Nombre", value: (r) => r.name }, { key: "v", label: "Ventas netas", right: true, value: (r) => r.net_sales, render: (r) => money(r.net_sales) },
            { key: "s", label: "Participación", right: true, value: (r) => r.share_pct, render: (r) => pct(r.share_pct) }, { key: "g", label: "Variación anual", right: true, value: (r) => r.growth_year_pct, render: (r) => <Change v={r.growth_year_pct} /> }] }}>
          <Load q={dim} h={300}>{(d) => <Compose d={d} by={by} />}</Load>
        </Panel>
        <Hours />
      </div>
      <Detail />
    </Page>
  );
}

function Trend({ d }: { d: P[] }) {
  const build = useCallback(timeline({ dates: d.map((r) => r.period), zoom: d.length > 40, series: [{ name: "Ventas netas", color: "real", data: d.map((r) => r.net_sales) }] }), [d]);
  return <Chart build={build} h={310} label="Evolución de ventas netas" />;
}

function Compose({ d, by }: { d: B[]; by: Dim }) {
  const a = useApp(), top = d.slice(0, 12);
  const build = useCallback(bars({ names: top.map((r) => r.name), values: top.map((r) => r.net_sales), extra: (i) => [["Participación", pct(d[i].share_pct)], ["Variación anual", d[i].growth_year_pct == null ? "–" : pct(d[i].growth_year_pct)]] }), [d]);
  const key = { branch: "suc", category: "cat", product: "prod", region: null }[by];
  return <><Chart build={build} h={Math.max(120, 30 * top.length + 10)} label="Ventas por dimensión" onPick={key ? (i) => a.set({ [key]: [d[i].id] }) : undefined} />
    {d.length > 12 && <p className="text-[13px] text-muted">Se muestran los 12 mayores de {d.length}. La tabla incluye todos.</p>}</>;
}

function Hours() {
  const [v, setV] = useState<"heat" | "hour" | "weekday">("heat");
  const h = useData<{ weekday: number; hour: number; net_sales: number }[]>("/sales/heatmap", {}, { enabled: v === "heat" }), b = useData<B[]>("/sales/breakdown", { by: v }, { enabled: v !== "heat" });
  return (
    <Panel title="Ritmo de venta" note={v === "heat" ? "Venta promedio por hora en cada día de la semana." : "Total del periodo."} aside={<Tabs label="Vista" value={v} onChange={setV} options={[["heat", "Hora y día"], ["hour", "Hora"], ["weekday", "Día"]]} />}>
      {v === "heat" ? <Load q={h} h={300}>{(d) => d.length ? <Heat d={d} /> : <Empty title="Sin tickets en este periodo">Este análisis requiere transacciones con hora. Las ventas diarias importadas no la incluyen.</Empty>}</Load>
        : <Load q={b} h={300}>{(d) => <Cols d={d} />}</Load>}
    </Panel>
  );
}
function Heat({ d }: { d: { weekday: number; hour: number; net_sales: number }[] }) {
  const lo = Math.min(...d.map((r) => r.hour)), hi = Math.max(...d.map((r) => r.hour));
  const build = useCallback(heat({ xs: Array.from({ length: hi - lo + 1 }, (_, i) => `${lo + i} h`), ys: WD, cells: d.map((r) => [r.hour - lo, r.weekday - 1, r.net_sales]) }), [d]);
  return <Chart build={build} h={320} label="Mapa de calor de venta promedio por hora y día de la semana" />;
}
function Cols({ d }: { d: B[] }) {
  const build = useCallback(columns({ names: d.map((r) => r.name), values: d.map((r) => r.net_sales) }), [d]);
  return <Chart build={build} h={300} label="Ventas por hora o día" />;
}

type Row = { sale_date: string; branch: string; sku: string; product: string; units_sold: number; gross_sales: number; discount_amount: number; net_sales: number; is_stockout: boolean };
function Detail() {
  const [page, setPage] = useState(1), [s, setS] = useState<[string, boolean]>(["sale_date", true]);
  const q = useData<{ items: Row[]; total: number; size: number }>("/sales", { page, size: 20, sort: s[0], desc: s[1] });
  const cols: [string, string, boolean][] = [["sale_date", "Fecha", false], ["branch", "Sucursal", false], ["product", "Producto", false], ["units_sold", "Unidades", true], ["discount_amount", "Descuento", true], ["net_sales", "Ventas netas", true]];
  return (
    <Panel title="Registros diarios">
      <Load q={q} h={400}>{(d) => { const pages = Math.max(1, Math.ceil(d.total / d.size)); return <>
        <div className="overflow-x-auto"><table className="w-full text-[13px]"><thead><tr className="border-b border-line text-muted">{cols.map(([k, t, r]) => <th key={k} aria-sort={s[0] === k ? (s[1] ? "descending" : "ascending") : "none"} className={cx("px-2 py-1.5", r ? "text-right" : "text-left")}>
          <Button kind="ghost" className="!px-0" onClick={() => { setS([k, s[0] === k ? !s[1] : true]); setPage(1); }}>{t}{s[0] === k && (s[1] ? " ↓" : " ↑")}</Button></th>)}</tr></thead>
          <tbody>{d.items.map((r, i) => <tr key={i} className="border-b border-line/60"><td className="whitespace-nowrap px-2 py-1.5">{day(r.sale_date, true)}</td><td className="px-2">{r.branch}</td><td className="px-2">{r.product}{r.is_stockout && <span className="ml-2 text-warn">Agotado</span>}</td>
            <td className="px-2 text-right">{num(r.units_sold)}</td><td className="px-2 text-right">{money(r.discount_amount)}</td><td className="px-2 text-right">{money(r.net_sales)}</td></tr>)}</tbody></table></div>
        <Pager page={Math.min(page, pages) - 1} pages={pages} total={d.total} onPage={(p) => setPage(p + 1)} /></>; }}</Load>
    </Panel>
  );
}
