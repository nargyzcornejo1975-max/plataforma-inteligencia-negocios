"use client";
import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useApp, useData } from "@/components/shell";
import { DataTable, Load, Msg, Page, Panel, PRIORITY, Tabs, Tag } from "@/components/ui";
import { send } from "@/lib/api";
import { day, money } from "@/lib/format";

type A = { id: number; kind: string; priority: string; alert_date: string; reason: string; recommendation: string; impact_amount: number | null; status: string; assignee: string | null };
const KIND: Record<string, string> = { meta: "Meta", agotamiento: "Agotamiento", merma: "Merma", tendencia: "Tendencia", anomalia: "Anomalía", modelo: "Modelo" };
const ST: Record<string, string> = { open: "Abierta", in_progress: "En seguimiento", resolved: "Resuelta", dismissed: "Descartada" };
const ORDER = ["critical", "high", "medium", "low"];

export default function Alerts() {
  const a = useApp(), qc = useQueryClient(), [status, setStatus] = useState<"active" | "all">("active"), [kind, setKind] = useState("todas");
  const q = useData<A[]>("/alerts", { status }, { dates: false });
  const upd = useMutation({
    mutationFn: (v: { id: number; status: string }) => send(`/alerts/${v.id}`, { status: v.status }, "PATCH"),
    onSuccess: () => { qc.invalidateQueries({ queryKey: ["/alerts"] }); qc.invalidateQueries({ queryKey: ["/dashboard"] }); },
  });
  const kinds = (d: A[]): [string, string][] => [["todas", "Todas"], ...Object.entries(KIND).filter(([k]) => d.some((x) => x.kind === k))];
  return (
    <Page title="Alertas" note="Se recalculan después de cada pronóstico. Una alerta se cierra sola cuando su causa desaparece."
      actions={<Tabs label="Mostrar" value={status} onChange={setStatus} options={[["active", "Activas"], ["all", "Todas"]]} />}>
      <Msg error={upd.error} />
      <Load q={q} h={420}>{(d) => <Panel title="Seguimiento" aside={<Tabs label="Tipo" value={kind} onChange={setKind} options={kinds(d)} />}>
        <DataTable key={kind} search name="alertas" rows={d.filter((x) => kind === "todas" || x.kind === kind)} cols={[
          { key: "p", label: "Prioridad", value: (r) => ORDER.indexOf(r.priority), render: (r) => <Tag tone={PRIORITY[r.priority][0]}>{PRIORITY[r.priority][1]}</Tag> },
          { key: "k", label: "Tipo", value: (r) => KIND[r.kind] ?? r.kind },
          { key: "r", label: "Motivo y recomendación", value: (r) => r.reason, render: (r) => <div className="min-w-[320px] max-w-[70ch]"><p>{r.reason}</p><p className="text-muted">{r.recommendation}</p></div> },
          { key: "i", label: "Impacto estimado", right: true, value: (r) => r.impact_amount, render: (r) => money(r.impact_amount) },
          { key: "d", label: "Fecha", value: (r) => r.alert_date, render: (r) => <span className="whitespace-nowrap">{day(r.alert_date)}</span> }, { key: "u", label: "Responsable", value: (r) => r.assignee },
          { key: "s", label: "Seguimiento", value: (r) => ST[r.status], render: (r) => a.can("alerts.manage") ? <select aria-label={`Estado de la alerta ${r.id}`} value={r.status} disabled={upd.isPending}
            onChange={(e) => upd.mutate({ id: r.id, status: e.target.value })}>{Object.entries(ST).map(([v, t]) => <option key={v} value={v}>{t}</option>)}</select> : ST[r.status] }]} />
      </Panel>}</Load>
    </Page>
  );
}
