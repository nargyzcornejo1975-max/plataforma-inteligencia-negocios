"use client";
import { useState } from "react";
import { useData } from "@/components/shell";
import { DataTable, Empty, Figure, Figures, Load, Page, Panel, Tabs, Tag, type Tone } from "@/components/ui";
import { money, num, pct } from "@/lib/format";

type R = { branch: string; sku: string; product: string; category: string; on_hand: number; on_order: number; lead_time_days: number; demand_lead: number; demand_7d: number; safety_stock: number; reorder_point: number; suggested_qty: number;
  coverage_days: number; coverage_capped: boolean; waste_risk_units: number; shortfall_units: number; status: string; purchase_cost: number; revenue_at_risk: number; stock_value: number; shelf_life_days: number | null };
type D = { run: object | null; rows: R[]; assumptions: { service_level: number; excess_days: number; note: string } };
const ST: Record<string, [Tone, string]> = { critico: ["bad", "Se agotará"], reordenar: ["warn", "Reordenar"], merma: ["warn", "Riesgo de merma"], excedente: ["real", "Excedente"], saludable: ["good", "Suficiente"], sin_demanda: ["muted", "Sin demanda"] };

export default function Inventory() {
  const q = useData<D>("/inventory", {}, { dates: false }), [f, setF] = useState("todos");
  return (
    <Page title="Inventario" note="Compara la existencia y los pedidos abiertos con la demanda pronosticada.">
      <Load q={q} h={500}>{(d) => { if (!d.run) return <Empty title="Aún no hay pronóstico de demanda">Entrene los modelos en el módulo Modelos para calcular el inventario requerido.</Empty>;
        const n = (s: string) => d.rows.filter((r) => r.status === s).length, sum = (k: "suggested_qty" | "purchase_cost" | "revenue_at_risk" | "stock_value") => d.rows.reduce((t, r) => t + r[k], 0);
        return <div className="space-y-4">
          <Figures>
            <Figure kind="real" label="Valor de existencias" value={money(sum("stock_value"))} note="A costo vigente" />
            <Figure kind="fc" label="Se agotarán antes de la entrega" value={num(n("critico"))} note={`${money(sum("revenue_at_risk"))} de venta en riesgo`} />
            <Figure kind="fc" label="Por reordenar" value={num(n("reordenar"))} />
            <Figure kind="fc" label="Compra sugerida" value={money(sum("purchase_cost"))} note={`${num(sum("suggested_qty"))} unidades`} />
          </Figures>
          <Panel title="Existencias por producto y sucursal" aside={<Tabs label="Estado" value={f} onChange={setF} options={[["todos", "Todos"], ["critico", "Se agotará"], ["reordenar", "Reordenar"], ["merma", "Merma"], ["excedente", "Excedente"]]} />}>
            <DataTable key={f} search name="inventario" rows={d.rows.filter((r) => f === "todos" || r.status === f)} initial={["i", -1]} cols={[
              { key: "p", label: "Producto", value: (r) => r.product }, { key: "b", label: "Sucursal", value: (r) => r.branch }, { key: "s", label: "Estado", value: (r) => ST[r.status][1], render: (r) => <Tag tone={ST[r.status][0]}>{ST[r.status][1]}</Tag> },
              { key: "h", label: "Existencia", right: true, value: (r) => r.on_hand }, { key: "o", label: "En pedido", right: true, value: (r) => r.on_order }, { key: "d", label: "Demanda 7 días", right: true, value: (r) => r.demand_7d, render: (r) => num(r.demand_7d) },
              { key: "c", label: "Cobertura (días)", right: true, value: (r) => r.coverage_days, render: (r) => r.coverage_capped ? "Más de 90" : num(r.coverage_days, 1) }, { key: "l", label: "Entrega (días)", right: true, value: (r) => r.lead_time_days },
              { key: "ss", label: "Stock de seguridad", right: true, value: (r) => r.safety_stock, render: (r) => num(r.safety_stock) }, { key: "rp", label: "Punto de reorden", right: true, value: (r) => r.reorder_point, render: (r) => num(r.reorder_point) },
              { key: "q", label: "Compra sugerida", right: true, value: (r) => r.suggested_qty, render: (r) => <b>{num(r.suggested_qty)}</b> }, { key: "i", label: "Venta en riesgo", right: true, value: (r) => r.revenue_at_risk, render: (r) => money(r.revenue_at_risk) }]} />
          </Panel>
          <Panel title="Supuestos del cálculo"><p className="max-w-[78ch] text-muted">Nivel de servicio objetivo de {pct(100 * d.assumptions.service_level, 0)}. Los perecederos se revisan a diario y su compra no supera la demanda prevista dentro de su vida útil; el resto se revisa cada 7 días. Se considera excedente una cobertura mayor a {d.assumptions.excess_days} días. {d.assumptions.note}</p></Panel>
        </div>; }}</Load>
    </Page>
  );
}
