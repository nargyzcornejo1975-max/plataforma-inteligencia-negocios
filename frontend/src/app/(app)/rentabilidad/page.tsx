"use client";
import { useCallback, useState } from "react";
import { bars, Chart } from "@/components/chart";
import { useData } from "@/components/shell";
import { DataTable, Empty, Figure, Figures, Load, Page, Panel, Tabs } from "@/components/ui";
import { money, num, pct } from "@/lib/format";

type R = { id: number; name: string; net_sales: number; cogs: number | null; discounts: number; waste_cost: number | null; gross_margin: number | null; gross_margin_pct: number | null; cost_pct: number | null; target_cost_pct: number | null; cost_deviation_pts: number | null; projected_revenue: number | null; projected_margin: number | null };
type T = { net_sales: number; cogs: number; discounts: number; waste_cost: number; gross_margin: number; gross_margin_pct: number | null; cost_pct: number | null; target_cost_pct: number | null; projected_revenue: number; projected_margin: number; projected_margin_pct: number | null };

export default function Profit() {
  const [by, setBy] = useState<"branch" | "category" | "product">("branch");
  const q = useData<{ rows: R[]; total: T }>("/forecasts/profitability", { by, horizon: 30 });
  return (
    <Page title="Rentabilidad" note="Margen bruto: ventas netas menos costo de ventas. No es utilidad neta: la plataforma no tiene gastos operativos ni impuestos."
      actions={<Tabs label="Agrupar" value={by} onChange={setBy} options={[["branch", "Sucursal"], ["category", "Categoría"], ["product", "Producto"]]} />}>
      <Load q={q} h={500}>{(d) => d.rows.length ? <View d={d} /> : <Empty title="Sin ventas en este periodo">Amplíe las fechas o quite filtros.</Empty>}</Load>
    </Page>
  );
}
function View({ d }: { d: { rows: R[]; total: T } }) {
  const t = d.total, top = [...d.rows].sort((a, b) => (b.gross_margin ?? 0) - (a.gross_margin ?? 0)).slice(0, 12);
  const build = useCallback(bars({ names: top.map((r) => r.name), values: top.map((r) => r.gross_margin), extra: (i) => [["Margen", pct(top[i].gross_margin_pct)]] }), [d]);
  return <div className="space-y-4">
    <Figures>
      <Figure kind="real" label="Margen bruto" value={money(t.gross_margin)} note={`${pct(t.gross_margin_pct)} de las ventas`} />
      <Figure kind="real" label="Costo de ventas" value={pct(t.cost_pct)} note={`Objetivo: ${pct(t.target_cost_pct)}`} />
      <Figure kind="real" label="Descuentos otorgados" value={money(t.discounts)} />
      <Figure kind="real" label="Costo de merma" value={money(t.waste_cost)} note="No incluido en el margen bruto" />
      <Figure kind="fc" label="Margen previsto, 30 días" value={money(t.projected_margin)} note={`${pct(t.projected_margin_pct)} de ${money(t.projected_revenue)}`} />
    </Figures>
    <Panel title="Aportación al margen bruto"><Chart build={build} h={Math.max(120, 30 * top.length + 10)} label="Margen bruto por grupo" /></Panel>
    <Panel title="Detalle"><DataTable search name="rentabilidad" rows={d.rows} cols={[{ key: "n", label: "Nombre", value: (r) => r.name }, { key: "v", label: "Ventas netas", right: true, value: (r) => r.net_sales, render: (r) => money(r.net_sales) },
      { key: "m", label: "Margen bruto", right: true, value: (r) => r.gross_margin, render: (r) => money(r.gross_margin) }, { key: "mp", label: "Margen", right: true, value: (r) => r.gross_margin_pct, render: (r) => pct(r.gross_margin_pct) },
      { key: "c", label: "Costo", right: true, value: (r) => r.cost_pct, render: (r) => pct(r.cost_pct) }, { key: "o", label: "Costo objetivo", right: true, value: (r) => r.target_cost_pct, render: (r) => pct(r.target_cost_pct) },
      { key: "d", label: "Desviación (puntos)", right: true, value: (r) => r.cost_deviation_pts, render: (r) => <span className={(r.cost_deviation_pts ?? 0) > 0 ? "text-bad" : "text-good"}>{(r.cost_deviation_pts ?? 0) > 0 ? "+" : ""}{num(r.cost_deviation_pts, 1)}</span> },
      { key: "w", label: "Merma", right: true, value: (r) => r.waste_cost, render: (r) => money(r.waste_cost) }, { key: "p", label: "Margen previsto 30 días", right: true, value: (r) => r.projected_margin, render: (r) => <span className="text-fc">{money(r.projected_margin)}</span> }]} /></Panel>
  </div>;
}
