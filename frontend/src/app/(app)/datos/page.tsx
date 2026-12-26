"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { useApp } from "@/components/shell";
import { Button, DataTable, Field, Figure, Figures, Load, Msg, Page, Panel, Tag, type Tone } from "@/components/ui";
import { download, get, send } from "@/lib/api";
import { day, dayNum, money, num, pct, stamp } from "@/lib/format";

type Entities = Record<string, { label: string; fields: { key: string; label: string; required: boolean }[] }>;
type Upload = { id: number; columns: string[]; mapping: Record<string, string | null>; rows_total: number; preview: (string | null)[][]; previous_import: { id: number; created_at: string } | null };
type Quality = { exact_duplicates: number; date_from?: string; date_to?: string; net_sales_total?: string };
type Validation = { rows_valid: number; rows_rejected: number; quality: Quality; errors: { row: number; field: string; error: string; value: string | null }[] };
type Done = { rows_inserted: number; rows_updated: number; rows_rejected: number; job_id: number | null };
type Import = { id: number; entity: string; filename: string; status: string; rows_rejected: number; rows_inserted: number; rows_updated: number; created_at: string; author: string | null };
type Stock = { date_from: string | null; date_to: string; rows: number; missing_days: number; transactions: number; rows_without_cost: number; weather_missing_pct: number };
type Content = { name: string; detail: string; rows: number; date_from: string | null; date_to: string | null };
const ST: Record<string, [Tone, string]> = { uploaded: ["muted", "Sin validar"], validated: ["warn", "Sin confirmar"], completed: ["good", "Completada"], failed: ["bad", "Fallida"] };

export default function Data() {
  const a = useApp(), qc = useQueryClient(), c = a.me.company.id;
  const [ent, setEnt] = useState("daily_sales"), [map, setMap] = useState<Record<string, string | null>>({});
  const ents = useQuery<Entities>({ queryKey: ["entities", c], queryFn: () => get("/data/entities") });
  const stat = useQuery<Stock>({ queryKey: ["quality", c], queryFn: () => get("/data/quality") });
  const hist = useQuery<Import[]>({ queryKey: ["imports", c], queryFn: () => get("/data/imports") });
  const cont = useQuery<Content[]>({ queryKey: ["contents", c], queryFn: () => get("/data/contents") });
  const tpl = useMutation({ mutationFn: () => download(`/data/template/${ent}`) });
  const up = useMutation({
    mutationFn: (f: File) => { const b = new FormData(); b.append("file", f); b.append("entity", ent); return send<Upload>("/data/import", b); },
    onSuccess: (r) => { setMap(r.mapping); val.reset(); conf.reset(); },
  });
  const val = useMutation({ mutationFn: () => send<Validation>(`/data/import/${up.data!.id}/validate`, { mapping: map }) });
  const conf = useMutation({ mutationFn: () => send<Done>(`/data/import/${up.data!.id}/confirm`), onSuccess: () => qc.invalidateQueries() });
  const reset = () => { up.reset(); val.reset(); conf.reset(); };
  const u = up.data, v = val.data, fields = ents.data?.[ent]?.fields ?? [];

  return (
    <Page title="Datos" note="Lo que Antela sabe de su negocio y dónde agregar más.">
      <Load q={stat} h={90}>{(s) => <Figures>
        <Figure label="Primer día con ventas" value={dayNum(s.date_from)} />
        <Figure label="Último día con ventas" value={dayNum(s.date_to)} />
        <Figure label="Registros diarios" value={num(s.rows)} note={`${num(s.rows_without_cost)} sin costo`} />
        <Figure label="Transacciones" value={num(s.transactions)} />
        <Figure label="Días sin datos" value={num(s.missing_days)} />
        <Figure label="Clima incompleto" value={pct(s.weather_missing_pct)} />
      </Figures>}</Load>

      <Panel title="Importar archivo" note="Ventas, metas o existencias desde Excel o CSV. Repetir un archivo actualiza los registros existentes: no los duplica.">
        {!u && <div className="flex flex-wrap items-end gap-3">
          <Field label="Contenido"><select value={ent} onChange={(e) => setEnt(e.target.value)}>{Object.entries(ents.data ?? {}).map(([k, x]) => <option key={k} value={k}>{x.label}</option>)}</select></Field>
          <Field label="Archivo .xlsx o .csv, hasta 20 MB"><input type="file" accept=".csv,.xlsx" disabled={up.isPending} onChange={(e) => { const f = e.target.files?.[0]; if (f) up.mutate(f); }} /></Field>
          <Button disabled={tpl.isPending} onClick={() => tpl.mutate()}>{tpl.isPending ? "Preparando…" : "Descargar plantilla"}</Button>
          {up.isPending && <span role="status" className="text-muted">Leyendo el archivo…</span>}
          <Msg error={up.error ?? tpl.error} />
        </div>}
        {u && conf.data && <div className="space-y-3">
          <Msg ok={`Importación completada: ${num(conf.data.rows_inserted)} registros nuevos, ${num(conf.data.rows_updated)} actualizados y ${num(conf.data.rows_rejected)} rechazados.`} />
          {conf.data.job_id && <p className="text-muted">Se solicitó actualizar los pronósticos con la nueva información. Puede seguir el avance en Modelos.</p>}
          <Button onClick={reset}>Importar otro archivo</Button>
        </div>}
        {u && !conf.data && <div className="space-y-4">
          {u.previous_import && <p className="text-warn">Este mismo archivo ya se importó el {stamp(u.previous_import.created_at)}. Si continúa, sus registros se actualizarán.</p>}
          <div>
            <h2 className="mb-2">Correspondencia de columnas</h2>
            <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">{fields.map((f) => (
              <Field key={f.key} label={`${f.label}${f.required ? " (obligatorio)" : ""}`}>
                <select value={map[f.key] ?? ""} onChange={(e) => { setMap({ ...map, [f.key]: e.target.value || null }); val.reset(); }}>
                  <option value="">No incluida</option>{u.columns.map((x) => <option key={x}>{x}</option>)}</select>
              </Field>))}</div>
          </div>
          <div>
            <h2 className="mb-2">Vista previa, {num(u.rows_total)} registros</h2>
            <div className="max-h-56 overflow-auto rounded-sm border border-line"><table className="w-full text-[13px]">
              <thead className="sticky top-0 bg-raised"><tr>{u.columns.map((x) => <th key={x} className="whitespace-nowrap px-2 py-1 text-left">{x}</th>)}</tr></thead>
              <tbody>{u.preview.slice(0, 8).map((r, i) => <tr key={i} className="border-t border-line/60">{r.map((x, j) => <td key={j} className="whitespace-nowrap px-2 py-1">{x}</td>)}</tr>)}</tbody>
            </table></div>
          </div>
          {v && <div className="space-y-3">
            <h2>Resultado de la validación</h2>
            <div className="grid gap-4 sm:grid-cols-4">
              <Figure label="Registros válidos" value={num(v.rows_valid)} /><Figure label="Rechazados" value={num(v.rows_rejected)} />
              <Figure label="Duplicados omitidos" value={num(v.quality.exact_duplicates)} />
              {v.quality.net_sales_total && <Figure label="Ventas netas por importar" value={money(+v.quality.net_sales_total)} note={`${day(v.quality.date_from)} a ${day(v.quality.date_to)}`} />}
            </div>
            {v.errors.length > 0 && <DataTable name="errores_de_importacion" size={8} rows={v.errors} cols={[
              { key: "r", label: "Fila", value: (r) => r.row }, { key: "f", label: "Campo", value: (r) => r.field },
              { key: "e", label: "Problema", value: (r) => r.error }, { key: "v", label: "Valor", value: (r) => r.value }]} />}
          </div>}
          <Msg error={val.error ?? conf.error} />
          <div className="flex gap-2">
            {v ? <Button kind="primary" disabled={!v.rows_valid || conf.isPending} onClick={() => conf.mutate()}>{conf.isPending ? "Importando…" : `Importar ${num(v.rows_valid)} registros`}</Button>
              : <Button kind="primary" disabled={val.isPending} onClick={() => val.mutate()}>{val.isPending ? "Validando…" : "Validar"}</Button>}
            <Button onClick={reset}>Cancelar</Button>
          </div>
        </div>}
      </Panel>

      <Panel title="Información guardada">
        <Load q={cont} h={300}>{(rows) => <DataTable name="informacion_guardada" rows={rows} size={12} cols={[
          { key: "n", label: "Información", value: (r) => r.name }, { key: "d", label: "Qué contiene", value: (r) => r.detail, render: (r) => <span className="text-muted">{r.detail}</span> },
          { key: "r", label: "Registros", right: true, value: (r) => r.rows, render: (r) => num(r.rows) },
          { key: "a", label: "Desde", right: true, value: (r) => r.date_from, render: (r) => (r.date_from ? dayNum(r.date_from) : "") }, { key: "b", label: "Hasta", right: true, value: (r) => r.date_to, render: (r) => (r.date_to ? dayNum(r.date_to) : "") }]} />}</Load>
      </Panel>

      <Panel title="Historial de importaciones">
        <Load q={hist} h={120}>{(h) => <DataTable name="importaciones" rows={h} size={10} cols={[
          { key: "d", label: "Fecha", value: (r) => r.created_at, render: (r) => stamp(r.created_at) }, { key: "f", label: "Archivo", value: (r) => r.filename },
          { key: "e", label: "Contenido", value: (r) => ents.data?.[r.entity]?.label ?? r.entity },
          { key: "s", label: "Estado", value: (r) => ST[r.status][1], render: (r) => <Tag tone={ST[r.status][0]}>{ST[r.status][1]}</Tag> },
          { key: "i", label: "Nuevos", right: true, value: (r) => r.rows_inserted }, { key: "u", label: "Actualizados", right: true, value: (r) => r.rows_updated },
          { key: "x", label: "Rechazados", right: true, value: (r) => r.rows_rejected }, { key: "a", label: "Usuario", value: (r) => r.author }]} />}</Load>
      </Panel>
    </Page>
  );
}
