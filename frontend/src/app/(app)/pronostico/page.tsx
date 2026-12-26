"use client";
import { useCallback, useMemo, useState } from "react";
import { bars, Chart, timeline } from "@/components/chart";
import { useApp, useData } from "@/components/shell";
import { DataTable, Empty, Figure, Figures, Legend, Load, Page, Panel, Tabs } from "@/components/ui";
import { ALGO, shift, day, money, num, pct } from "@/lib/format";
import { get } from "@/lib/api";
import { useQuery } from "@tanstack/react-query";

type R = { date: string; horizon: number; branch_id: number; branch: string; predicted: number; lower: number | null; upper: number | null };
type FC = { run: { origin_date: string; algorithm: string; version: number } | null; rows: R[]; totals: { predicted: number; by_branch: { branch_id: number; branch: string; predicted: number }[] } | null };
type Acc = { rows: { date: string; branch_id: number; predicted: number; lower: number; upper: number; actual: number }[]; wape: number | null; bias: number | null; coverage: number | null };

export default function Forecast() {
  const [h, setH] = useState(30);
  const q = useData<FC>("/forecasts/sales", { horizon: h }, { dates: false });
  return (
    <Page title="Pronóstico de ventas" note={q.data?.run ? `${ALGO[q.data.run.algorithm]}, versión ${q.data.run.version}, con datos hasta el ${day(q.data.run.origin_date, true)}.` : undefined}
      actions={<Tabs label="Horizonte" value={h} onChange={setH} options={[[1, "1 día"], [7, "7"], [15, "15"], [30, "30"], [60, "60"], [90, "90 días"]]} />}>
      <Load q={q} h={480}>{(d) => d.run && d.totals ? <View d={d} h={h} /> : <Empty title="Aún no hay pronósticos">Entrene los modelos en el módulo Modelos.</Empty>}</Load>
      <Accuracy />
    </Page>
  );
}

function View({ d, h }: { d: FC; h: number }) {
  const a = useApp(), to = d.run!.origin_date, from = shift(to, -Math.max(41, h - 1));
  const hist = useQuery<{ period: string; net_sales: number }[]>({ queryKey: ["hist", a.me.company.id, a.scope, from, to], queryFn: () => get("/sales/daily", { ...a.scope, date_from: from, date_to: to }) });
  const one = d.totals!.by_branch.length === 1;
  const days = useMemo(() => {
    const m = new Map<string, { p: number; lo: number | null; hi: number | null }>();
    d.rows.forEach((r) => m.set(r.date, { p: (m.get(r.date)?.p ?? 0) + r.predicted, lo: one ? r.lower : null, hi: one ? r.upper : null }));
    return [...m].map(([date, x]) => ({ date, ...x }));
  }, [d.rows, one]);
  const build = useCallback((() => {
    const hs = hist.data ?? [], pad = hs.map(() => null);
    return timeline({ zoom: true, today: hs.at(-1)?.period, dates: [...hs.map((r) => r.period), ...days.map((r) => r.date)],
      band: days.some((r) => r.lo != null) ? { lo: [...pad, ...days.map((r) => r.lo)], hi: [...pad, ...days.map((r) => r.hi)] } : undefined,
      series: [{ name: "Observado", color: "real", data: [...hs.map((r) => r.net_sales), ...days.map(() => null)] }, { name: "Pronosticado", color: "fc", data: [...pad, ...days.map((r) => r.p)] }] });
  })(), [hist.data, days]);
  const cmp = useCallback(bars({ names: d.totals!.by_branch.map((b) => b.branch), values: d.totals!.by_branch.map((b) => b.predicted), color: "fc" }), [d]);
  const top = days.reduce((m, r) => (r.p > m.p ? r : m), days[0]);
  return (
    <div className="space-y-4">
      <Figures>
        <Figure kind="fc" label={h === 1 ? "Mañana" : `Próximos ${h} días`} value={money(d.totals!.predicted)} />
        <Figure kind="fc" label="Promedio diario" value={money(d.totals!.predicted / days.length)} />
        <Figure kind="fc" label="Día más alto" value={day(top.date)} note={money(top.p)} />
      </Figures>
      <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(280px,1fr)]">
        <Panel title="Observado y pronosticado" note={one ? "Banda: intervalo del 80%." : "Seleccione una sola sucursal, sin filtro de producto, para ver el intervalo del 80%."} aside={<Legend items={[["var(--real)", "Observado"], ["var(--fc)", "Pronosticado"]]} />}>
          <Load q={hist} h={330}>{() => <Chart build={build} h={330} label={`Ventas observadas y pronóstico a ${h} días`} />}</Load></Panel>
        <Panel title="Total por sucursal"><Chart build={cmp} h={Math.max(120, 46 * d.totals!.by_branch.length)} label="Pronóstico total por sucursal" /></Panel>
      </div>
      <Panel title="Pronóstico diario"><DataTable name="pronostico" rows={d.rows} cols={[
        { key: "d", label: "Fecha", value: (r) => r.date, render: (r) => day(r.date, true) }, { key: "b", label: "Sucursal", value: (r) => r.branch },
        { key: "l", label: "Escenario inferior", right: true, value: (r) => r.lower, render: (r) => money(r.lower) }, { key: "p", label: "Pronóstico central", right: true, value: (r) => r.predicted, render: (r) => <b>{money(r.predicted)}</b> },
        { key: "u", label: "Escenario superior", right: true, value: (r) => r.upper, render: (r) => money(r.upper) }]} /></Panel>
    </div>
  );
}

function Accuracy() {
  const a = useApp(), [lead, setLead] = useState(7);
  const q = useData<Acc>("/forecasts/accuracy", { lead, date_from: a.me.as_of ? shift(a.me.as_of, -89) : null, date_to: a.me.as_of }, { dates: false });
  const build = useCallback((() => {
    const m = new Map<string, { a: number; p: number }>();
    q.data?.rows.forEach((r) => { const x = m.get(r.date) ?? { a: 0, p: 0 }; m.set(r.date, { a: x.a + r.actual, p: x.p + r.predicted }); });
    const v = [...m];
    return timeline({ dates: v.map((x) => x[0]), series: [{ name: "Real", color: "real", data: v.map((x) => x[1].a) }, { name: "Pronosticado entonces", color: "fc", data: v.map((x) => x[1].p) }] });
  })(), [q.data]);
  return (
    <Panel title="Qué tan bien habría acertado" note="Simulación sobre el periodo de prueba, con un modelo que no vio esos días. Los filtros de producto no se aplican."
      aside={<Tabs label="Anticipación" value={lead} onChange={setLead} options={[[1, "1 día antes"], [7, "7 días"], [30, "30 días"]]} />}>
      <Load q={q} h={300}>{(d) => d.rows.length ? <>
        <div className="mb-3 grid gap-4 sm:grid-cols-3"><Figure label="Error absoluto ponderado (WAPE)" value={pct(d.wape)} /><Figure label="Sesgo" value={pct(d.bias)} note={(d.bias ?? 0) > 0 ? "Pronosticó de más" : "Pronosticó de menos"} /><Figure label="Días dentro del intervalo" value={pct(d.coverage)} note="Nivel nominal: 80%" /></div>
        <Legend items={[["var(--real)", "Real"], ["var(--fc)", "Pronosticado entonces"]]} /><Chart build={build} h={260} label={`Real frente a pronosticado con al menos ${lead} días de anticipación`} />
        <p className="text-[13px] text-muted">{num(d.rows.length)} pronósticos por sucursal evaluados.</p></> : <Empty title="Sin evaluación disponible">Se genera al entrenar un modelo.</Empty>}</Load>
    </Panel>
  );
}
