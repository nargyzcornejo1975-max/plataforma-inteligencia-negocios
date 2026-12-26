"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useApp } from "@/components/shell";
import { Button, Change, DataTable, Empty, Field, Load, Msg, Page, Panel } from "@/components/ui";
import { get, send } from "@/lib/api";
import { money, num, pct, stamp } from "@/lib/format";

type T = {
  base_revenue: number; base_units: number; base_margin: number; units: number; lost_units: number; revenue: number; margin: number;
  margin_after_promo: number; promo_budget: number; attainment_pct?: number; base_attainment_pct?: number;
};
type Res = { rows: { id: number; name: string; base_revenue: number; revenue: number; margin: number }[]; total: T; assumptions: { note: string } };
const ZERO = { horizon: 30, price_pct: 0, discount_pct: 0, growth_pct: 0, cost_pct: 0, hours_pct: 0, elasticity: -1, promo_budget: 0 };
type In = typeof ZERO;
const SLIDERS: [keyof In, string, number, number, number][] = [
  ["price_pct", "Precio de venta", -30, 50, 1], ["discount_pct", "Descuento", 0, 50, 1], ["growth_pct", "Crecimiento esperado", -30, 50, 1],
  ["cost_pct", "Costo de los productos", -30, 50, 1], ["hours_pct", "Horas de operación", -50, 50, 5]];

export default function Scenarios() {
  const a = useApp(), qc = useQueryClient();
  const [x, setX] = useState<In>(ZERO), [supply, setSupply] = useState(""), [target, setTarget] = useState(""), [name, setName] = useState("");
  const body = { ...x, ...a.f, supply_pct: supply === "" ? null : +supply, target: target === "" ? null : +target };
  const run = useMutation({
    mutationFn: (n?: string) => send<Res>("/scenarios/simulate", { ...body, name: n || null }),
    onSuccess: (_, n) => { if (n) { setName(""); qc.invalidateQueries({ queryKey: ["scenarios"] }); } },
  });
  const saved = useQuery<{ id: number; name: string; results: T; created_at: string }[]>({ queryKey: ["scenarios", a.me.company.id], queryFn: () => get("/scenarios") });
  const set = (k: keyof In, v: number) => setX({ ...x, [k]: v });
  return (
    <Page title="Escenarios" note="Resultados hipotéticos sobre el pronóstico oficial. No lo modifican ni demuestran relaciones de causa y efecto.">
      <div className="grid gap-4 xl:grid-cols-[360px_minmax(0,1fr)]">
        <Panel title="Qué cambiaría">
          <form className="space-y-3.5" onSubmit={(e) => { e.preventDefault(); run.mutate(undefined); }}>
            <Field label="Periodo"><select value={x.horizon} onChange={(e) => set("horizon", +e.target.value)}>
              <option value={7}>Próximos 7 días</option><option value={30}>Próximos 30 días</option><option value={90}>Próximos 90 días</option></select></Field>
            {SLIDERS.map(([k, t, lo, hi, st]) => (
              <label key={k} className="block text-[13px]">
                <span className="flex justify-between"><span className="text-muted">{t}</span><b>{x[k] > 0 ? "+" : ""}{x[k]}%</b></span>
                <input type="range" className="w-full" min={lo} max={hi} step={st} value={x[k]} onChange={(e) => set(k, +e.target.value)} />
              </label>))}
            <label className="block text-[13px]">
              <span className="flex justify-between"><span className="text-muted">Elasticidad supuesta de la demanda</span><b>{num(x.elasticity, 1)}</b></span>
              <input type="range" className="w-full" min={-3} max={0} step={0.1} value={x.elasticity} onChange={(e) => set("elasticity", +e.target.value)} />
              <span className="text-muted">Con {num(x.elasticity, 1)}, subir el precio 1% cambia las unidades alrededor de {num(x.elasticity, 1)}%.</span>
            </label>
            <Field label="Presupuesto promocional"><input type="number" min={0} value={x.promo_budget || ""} placeholder="0" onChange={(e) => set("promo_budget", +e.target.value)} /></Field>
            <Field label="Inventario disponible (% de la demanda prevista)" hint="Vacío: sin límite"><input type="number" min={0} max={300} value={supply} onChange={(e) => setSupply(e.target.value)} /></Field>
            <Field label="Meta de ventas del periodo" hint="Opcional"><input type="number" min={0} value={target} onChange={(e) => setTarget(e.target.value)} /></Field>
            <div className="flex gap-2">
              <Button kind="primary" type="submit" disabled={run.isPending}>{run.isPending ? "Simulando…" : "Simular"}</Button>
              <Button onClick={() => { setX(ZERO); setSupply(""); setTarget(""); run.reset(); }}>Restablecer</Button>
            </div>
          </form>
        </Panel>
        <div className="min-w-0 space-y-4">
          <Msg error={run.error} />
          {run.data ? <Result r={run.data} name={name} setName={setName} busy={run.isPending} onSave={() => run.mutate(name)} />
            : <Empty title="Ajuste las variables y simule">El resultado se comparará con el pronóstico oficial de las sucursales y productos filtrados.</Empty>}
          <Panel title="Escenarios guardados">
            <Load q={saved} h={80}>{(s) => <DataTable name="escenarios" rows={s} size={8} cols={[
              { key: "n", label: "Nombre", value: (y) => y.name }, { key: "d", label: "Creado", value: (y) => y.created_at, render: (y) => stamp(y.created_at) },
              { key: "r", label: "Ventas", right: true, value: (y) => y.results.revenue, render: (y) => money(y.results.revenue) },
              { key: "m", label: "Margen", right: true, value: (y) => y.results.margin, render: (y) => money(y.results.margin) }]} />}</Load>
          </Panel>
        </div>
      </div>
    </Page>
  );
}

function Result({ r, name, setName, busy, onSave }: { r: Res; name: string; setName: (s: string) => void; busy: boolean; onSave: () => void }) {
  const t = r.total;
  const lines: [string, number, number, (v: number) => string][] = [
    ["Ventas", t.base_revenue, t.revenue, money], ["Unidades vendidas", t.base_units, t.units, num], ["Margen bruto", t.base_margin, t.margin, money]];
  if (t.promo_budget) lines.push(["Margen después de promoción", t.base_margin, t.margin_after_promo, money]);
  if (t.attainment_pct != null) lines.push(["Cumplimiento de la meta", t.base_attainment_pct!, t.attainment_pct, pct]);
  return (
    <Panel title="Escenario hipotético frente al pronóstico oficial" className="border-dashed !border-muted" note={r.assumptions.note}>
      <div className="overflow-x-auto"><table className="w-full">
        <thead><tr className="border-b border-line text-[13px] text-muted"><th className="py-1.5 text-left">Indicador</th><th className="text-right">Pronóstico oficial</th><th className="text-right">Escenario</th><th className="text-right">Cambio</th></tr></thead>
        <tbody>{lines.map(([k, b, v, f]) => <tr key={k} className="border-b border-line/60"><td className="py-2">{k}</td><td className="text-right text-fc">{f(b)}</td><td className="text-right font-semibold">{f(v)}</td><td className="text-right"><Change v={b ? 100 * (v / b - 1) : null} /></td></tr>)}</tbody>
      </table></div>
      {t.lost_units > 0.5 && <p className="mt-3 text-warn">El inventario indicado dejaría sin atender {num(t.lost_units)} unidades de demanda.</p>}
      <div className="mt-4"><DataTable name="escenario" rows={r.rows} cols={[
        { key: "n", label: "Sucursal", value: (y) => y.name }, { key: "b", label: "Ventas oficiales", right: true, value: (y) => y.base_revenue, render: (y) => money(y.base_revenue) },
        { key: "r", label: "Ventas del escenario", right: true, value: (y) => y.revenue, render: (y) => money(y.revenue) },
        { key: "m", label: "Margen del escenario", right: true, value: (y) => y.margin, render: (y) => money(y.margin) }]} /></div>
      <form className="mt-3 flex flex-wrap items-end gap-2" onSubmit={(e) => { e.preventDefault(); onSave(); }}>
        <Field label="Guardar con el nombre"><input value={name} onChange={(e) => setName(e.target.value)} maxLength={150} required /></Field>
        <Button type="submit" disabled={busy}>Guardar escenario</Button>
      </form>
    </Panel>
  );
}
