"use client";
import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef, useState } from "react";
import { useApp } from "@/components/shell";
import { Button, DataTable, Empty, Figure, Figures, Load, Msg, Page, Panel, Tabs, Tag, type Col, type Tone } from "@/components/ui";
import { get, send } from "@/lib/api";
import { ALGO, day, num, pct, stamp } from "@/lib/format";

type M = { wape: number | null; mae: number | null; rmse: number | null; mape: number | null; smape: number | null; bias: number | null; coverage: number | null };
type V = {
  id: number; task: string; version: number; algorithm: string; status: string; promotion_note: string; created_at: string; last_run_at: string | null; run_id: number;
  data_from: string; data_to: string; data_hash: string; seconds: number; hyperparameters: object; features: string[];
  summary: { test: M; skill_vs_seasonal_naive: number; seasonal_naive_test_wape: number; test_from: string; test_to: string };
};
type Mon = { matured_points: number; live_wape: number | null; backtest_wape: number | null; checked_at: string };
type D = { versions: V[]; monitoring: Mon | null; schedule: Record<string, string | number> | null };
type Job = { id: number; label: string; status: string; message: string | null; created_at: string; finished_at: string | null };
type Met = M & { algorithm: string; split: string; dim_value: string; n: number };

const ST: Record<string, [Tone, string]> = { active: ["good", "Activo"], inactive: ["muted", "Inactivo"], candidate: ["warn", "Candidato"] };
const JS: Record<string, [Tone, string]> = { queued: ["muted", "En espera"], running: ["fc", "En curso"], done: ["good", "Completada"], failed: ["bad", "Fallida"] };
const WD = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"];
const pending = (j?: Job[]) => !!j?.some((x) => x.status === "queued" || x.status === "running");

export default function Models() {
  const a = useApp(), qc = useQueryClient(), c = a.me.company.id, manage = a.can("models.manage"), [task, setTask] = useState("branch_sales");
  const q = useQuery<D>({ queryKey: ["models", c], queryFn: () => get("/models") });
  const jobs = useQuery<Job[]>({ queryKey: ["jobs", c], queryFn: () => get("/jobs"), refetchInterval: (s) => (pending(s.state.data) ? 4000 : false) });
  const busy = pending(jobs.data), was = useRef(false);
  useEffect(() => { if (was.current && !busy) qc.invalidateQueries({ predicate: (x) => x.queryKey[0] !== "jobs" }); was.current = busy; }, [busy, qc]);
  const act = useMutation({ mutationFn: (p: string) => send(p), onSuccess: () => { qc.invalidateQueries({ queryKey: ["jobs"] }); qc.invalidateQueries({ queryKey: ["models"] }); } });
  const off = busy || act.isPending;
  return (
    <Page title="Modelos" note="Un modelo nuevo solo reemplaza al activo si supera a Seasonal Naive por 5% o más y no pierde ventaja frente al actual."
      actions={manage && <><Button disabled={off} onClick={() => act.mutate("/forecasts/generate")}>Actualizar pronósticos</Button><Button kind="primary" disabled={off} onClick={() => act.mutate("/models/train")}>Entrenar modelos</Button></>}>
      <Msg error={act.error} />
      <Tabs label="Modelo" value={task} onChange={setTask} options={[["branch_sales", "Ventas por sucursal"], ["product_demand", "Demanda por producto"]]} />
      <Load q={q} h={420}>{(d) => <Task key={task} d={d} task={task} manage={manage} off={off} act={(p) => act.mutate(p)} />}</Load>
      <Panel title="Tareas"><Load q={jobs} h={120}>{(j) => <DataTable name="tareas" rows={j} size={8} cols={[
        { key: "l", label: "Tarea", value: (r) => r.label }, { key: "s", label: "Estado", value: (r) => JS[r.status][1], render: (r) => <Tag tone={JS[r.status][0]}>{JS[r.status][1]}</Tag> },
        { key: "c", label: "Solicitada", value: (r) => r.created_at, render: (r) => stamp(r.created_at) }, { key: "f", label: "Terminó", value: (r) => r.finished_at, render: (r) => stamp(r.finished_at) },
        { key: "m", label: "Detalle", value: (r) => r.message }]} />}</Load></Panel>
    </Page>
  );
}

function Task({ d, task, manage, off, act }: { d: D; task: string; manage: boolean; off: boolean; act: (p: string) => void }) {
  const vs = d.versions.filter((v) => v.task === task), on = vs.find((v) => v.status === "active") ?? vs[0];
  if (!on) return <Empty title="Aún no hay modelos entrenados">Se necesitan al menos 660 días de historia. Use Entrenar modelos para comenzar.</Empty>;
  const s = on.summary, m = d.monitoring, sc = d.schedule;
  const cols: Col<V>[] = [
    { key: "v", label: "Versión", value: (r) => r.version }, { key: "a", label: "Algoritmo", value: (r) => ALGO[r.algorithm] },
    { key: "s", label: "Estado", value: (r) => ST[r.status][1], render: (r) => <Tag tone={ST[r.status][0]}>{ST[r.status][1]}</Tag> },
    { key: "w", label: "WAPE en prueba", right: true, value: (r) => r.summary.test.wape, render: (r) => pct(r.summary.test.wape) },
    { key: "t", label: "Entrenado", value: (r) => r.created_at, render: (r) => stamp(r.created_at) }, { key: "l", label: "Último uso", value: (r) => r.last_run_at, render: (r) => stamp(r.last_run_at) },
    { key: "n", label: "Resultado", value: (r) => r.promotion_note, render: (r) => <span className="block max-w-[52ch] text-muted">{r.promotion_note}</span> }];
  if (manage) cols.push({ key: "x", label: "Acción", value: () => "", render: (r) => r.status === "active" ? <Button disabled={off} onClick={() => act(`/models/${r.id}/deactivate`)}>Desactivar</Button>
    : <Button disabled={off} onClick={() => act(`/models/${r.id}/activate`)}>Activar</Button> });
  const facts: [string, string][] = [["Datos", `${day(on.data_from, true)} al ${day(on.data_to, true)}`], ["Huella de los datos", on.data_hash.slice(0, 16)],
    ["Hiperparámetros", Object.entries(on.hyperparameters).map(([k, v]) => `${k}=${v}`).join(", ") || "Ninguno"], ["Variables", `${on.features.length}: ${on.features.join(", ")}`], ["Duración", `${num(on.seconds)} segundos`]];
  return (
    <div className="space-y-4">
      <Figures>
        <Figure label="Modelo" value={`${ALGO[on.algorithm]} v${on.version}`} note={ST[on.status][1]} />
        <Figure label="WAPE en prueba" value={pct(s.test.wape)} note={`Seasonal Naive: ${pct(s.seasonal_naive_test_wape)}`} />
        <Figure label="Mejora sobre Seasonal Naive" value={pct(100 * s.skill_vs_seasonal_naive)} />
        <Figure label="Sesgo" value={pct(s.test.bias)} />
        <Figure label="Cobertura del intervalo del 80%" value={pct(s.test.coverage)} />
      </Figures>
      <Metrics run={on.run_id} algo={on.algorithm} period={`Prueba: ${day(s.test_from, true)} al ${day(s.test_to, true)}.`} demand={task === "product_demand"} />
      <Panel title="Versiones"><DataTable name="versiones" rows={vs} size={8} cols={cols} /></Panel>
      <div className="grid gap-4 xl:grid-cols-2">
        <Panel title="Ficha técnica"><dl className="grid grid-cols-[auto_1fr] gap-x-4 gap-y-1.5 text-[13px]">
          {facts.map(([k, v]) => <div key={k} className="contents"><dt className="text-muted">{k}</dt><dd className="min-w-0 break-words">{v}</dd></div>)}</dl></Panel>
        <Panel title="Vigilancia y programación"><div className="space-y-2">
          {m ? <p>{m.matured_points ? `Error real de los pronósticos ya vencidos: ${pct(m.live_wape)}, frente a ${pct(m.backtest_wape)} en prueba.` : "Todavía no hay pronósticos oficiales vencidos que comparar con ventas reales."} <span className="text-muted">Última revisión: {stamp(m.checked_at)}</span></p>
            : <p className="text-muted">Aún no se ha ejecutado la revisión diaria.</p>}
          {sc && <p className="text-muted">Pronósticos a las {sc.forecast}, alertas a las {sc.alerts} y revisión a las {sc.monitor}, cada día. Reentrenamiento cada {WD[+sc.retrain_weekday]} a las {sc.retrain}. Requiere el proceso de tareas activo.</p>}
        </div></Panel>
      </div>
    </div>
  );
}

function Metrics({ run, algo, period, demand }: { run: number; algo: string; period: string; demand: boolean }) {
  const [dim, setDim] = useState("overall");
  const q = useQuery<Met[]>({ queryKey: ["metrics", run, dim], queryFn: () => get("/models/metrics", { run_id: run, dimension: dim }) });
  const n = (k: keyof M, label: string, f: (v: number | null) => string): Col<Met> => ({ key: k, label, right: true, value: (r) => r[k], render: (r) => f(r[k]) });
  const dims: [string, string][] = [["overall", "Algoritmo"], ["horizon", "Horizonte"], ["branch", "Sucursal"], ["month", "Mes"]];
  if (demand) dims.push(["category", "Categoría"], ["product", "Producto"]);
  const size = (v: number | null) => num(v, demand ? 2 : 0), p1 = (v: number | null) => pct(v);
  return (
    <Panel title={dim === "overall" ? "Comparación de algoritmos" : "Error por segmento"} aside={<Tabs label="Ver por" value={dim} onChange={setDim} options={dims} />}
      note={`${period} La validación elige el algoritmo; la prueba solo mide.${demand ? " Los días con agotado se excluyen porque no revelan la demanda real." : ""}`}>
      <Load q={q} h={260}>{(d) => <DataTable key={dim} name={`metricas_${dim}`} rows={d.filter((r) => r.split === "test")} size={12} initial={dim === "overall" ? ["wape", 1] : undefined} cols={[
        ...(dim === "overall" ? [] : [{ key: "d", label: dim === "horizon" ? "Días de anticipación" : "Segmento", value: (r: Met) => r.dim_value }]),
        { key: "a", label: "Algoritmo", value: (r) => ALGO[r.algorithm], render: (r) => r.algorithm === algo ? <b>{ALGO[r.algorithm]}</b> : ALGO[r.algorithm] },
        n("wape", "WAPE", p1), n("mae", "MAE", size), n("rmse", "RMSE", size), n("mape", "MAPE", p1), n("smape", "sMAPE", p1), n("bias", "Sesgo", p1), n("coverage", "Cobertura", p1),
        { key: "n", label: "Casos", right: true, value: (r) => r.n, render: (r) => num(r.n) }]} />}</Load>
    </Panel>
  );
}
