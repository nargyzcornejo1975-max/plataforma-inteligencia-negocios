"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useApp } from "@/components/shell";
import { Button, DataTable, Field, Load, Msg, Page, Panel, Tabs } from "@/components/ui";
import { download, get } from "@/lib/api";
import { day, stamp } from "@/lib/format";

type D = { kinds: { key: string; label: string }[]; history: { id: number; kind: string; format: string; created_at: string; author: string | null }[] };

export default function Reports() {
  const a = useApp(), qc = useQueryClient(), [kind, setKind] = useState("ejecutivo"), [fmt, setFmt] = useState<"pdf" | "xlsx" | "csv">("pdf");
  const q = useQuery<D>({ queryKey: ["reports", a.me.company.id], queryFn: () => get("/reports") });
  const run = useMutation({
    mutationFn: () => download("/reports/generate", { kind, format: fmt, date_from: a.from, date_to: a.to, ...a.f }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["reports"] }),
  });
  return (
    <Page title="Reportes" note="Use PDF para compartir o imprimir, y Excel para trabajar las cifras. Se aplican el periodo y los filtros de la barra superior.">
      <Load q={q} h={300}>{(d) => <div className="space-y-4">
        <Panel title="Generar reporte" note={`Periodo: ${day(a.from, true)} al ${day(a.to, true)}.`}>
          <div className="flex flex-wrap items-end gap-4">
            <Field label="Contenido"><select value={kind} onChange={(e) => setKind(e.target.value)}>{d.kinds.map((k) => <option key={k.key} value={k.key}>{k.label}</option>)}</select></Field>
            <div className="text-[13px]"><p className="mb-1 text-muted">Formato</p><Tabs label="Formato" value={fmt} onChange={setFmt} options={[["pdf", "PDF"], ["xlsx", "Excel"], ["csv", "CSV"]]} /></div>
            <Button kind="primary" disabled={run.isPending} onClick={() => run.mutate()}>{run.isPending ? "Generando…" : "Generar reporte"}</Button>
          </div>
          <div className="mt-2"><Msg error={run.error} ok={run.isSuccess && "Reporte generado. Revise sus descargas."} /></div>
        </Panel>
        <Panel title="Reportes generados"><DataTable name="reportes" rows={d.history} size={10} cols={[
          { key: "d", label: "Fecha", value: (r) => r.created_at, render: (r) => stamp(r.created_at) }, { key: "k", label: "Contenido", value: (r) => d.kinds.find((k) => k.key === r.kind)?.label ?? r.kind },
          { key: "f", label: "Formato", value: (r) => r.format.toUpperCase() }, { key: "a", label: "Usuario", value: (r) => r.author }]} /></Panel>
      </div>}</Load>
    </Page>
  );
}
