"use client";
import type { UseQueryResult } from "@tanstack/react-query";
import { ArrowDown, ArrowUp, ChartLine, Download, Search, Table2 } from "lucide-react";
import { useMemo, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { save } from "@/lib/api";
import { delta, num } from "@/lib/format";

export const cx = (...c: (string | false | null | undefined)[]) => c.filter(Boolean).join(" ");

export function Button({ kind = "plain", className, ...p }: ButtonHTMLAttributes<HTMLButtonElement> & { kind?: "plain" | "primary" | "ghost" }) {
  return <button type="button" {...p} className={cx(
    "inline-flex min-h-8 items-center justify-center gap-1.5 rounded-sm px-3.5 text-sm font-medium transition-colors disabled:cursor-not-allowed disabled:opacity-50",
    kind === "primary" && "bg-[var(--btn)] font-semibold text-[var(--btn-ink)] hover:bg-[var(--btn-hover)]",
    kind === "plain" && "border border-line bg-raised hover:border-muted",
    kind === "ghost" && "px-2 text-muted hover:text-ink", className)} />;
}

export function Page({ title, note, actions, children }: { title: string; note?: ReactNode; actions?: ReactNode; children: ReactNode }) {
  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-end justify-between gap-3">
        <div><h1>{title}</h1>{note && <p className="mt-1 max-w-[78ch] text-muted">{note}</p>}</div>
        {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
      </div>
      {children}
    </div>
  );
}

export type Col<T> = {
  key: string; label: string; right?: boolean; value: (r: T) => string | number | null | undefined; render?: (r: T) => ReactNode;
};

/** Panel con vista de tabla alternativa: toda gráfica puede leerse también como datos. */
export function Panel<T>({ title, note, aside, table, className, children }: {
  title?: string; note?: ReactNode; aside?: ReactNode; table?: { cols: Col<T>[]; rows: T[]; name: string }; className?: string; children: ReactNode;
}) {
  const [asTable, setAsTable] = useState(false);
  return (
    <section className={cx("min-w-0 rounded-md bg-panel p-4 sm:p-5", className)}>
      {(title || aside || table) && (
        <header className="mb-3 flex flex-wrap items-start justify-between gap-2">
          <div>{title && <h2>{title}</h2>}{note && <p className="mt-0.5 max-w-[78ch] text-[13px] text-muted">{note}</p>}</div>
          <div className="flex items-center gap-2">
            {aside}
            {table && <Button kind="ghost" aria-pressed={asTable} onClick={() => setAsTable(!asTable)}>
              {asTable ? <ChartLine size={15} aria-hidden /> : <Table2 size={15} aria-hidden />}{asTable ? "Ver gráfica" : "Ver tabla"}
            </Button>}
          </div>
        </header>
      )}
      {asTable && table ? <DataTable {...table} size={12} /> : children}
    </section>
  );
}

export function Tabs<V extends string | number>({ value, onChange, options, label }: { value: V; onChange: (v: V) => void; options: [V, string][]; label: string }) {
  return (
    <div role="group" aria-label={label} className="inline-flex flex-wrap rounded-sm border border-line bg-raised p-0.5">
      {options.map(([v, t]) => (
        <button key={v} type="button" aria-pressed={v === value} onClick={() => onChange(v)}
          className={cx("min-h-7 rounded-[8px] px-3 text-[13px]", v === value ? "bg-[var(--btn)] font-semibold text-[var(--btn-ink)]" : "text-muted hover:text-ink")}>{t}</button>
      ))}
    </div>
  );
}

/** Cifra principal. `kind` marca si es un hecho observado o un pronóstico. */
export function Figure({ label, value, kind, change, changeNote, note }: { label: string; value: string; kind?: "real" | "fc"; change?: number | null; changeNote?: string; note?: ReactNode }) {
  return (
    <div className="min-w-0 border-l-2 pl-3" style={{ borderColor: kind === "real" ? "var(--real)" : kind === "fc" ? "var(--fc)" : "var(--line)" }}>
      <div className="text-[13px] text-muted">{label}</div>
      <div className="fig break-words">{value}</div>
      {change != null && <div className="text-[13px]"><Change v={change} /> <span className="text-muted">{changeNote}</span></div>}
      {note && <div className="text-[13px] text-muted">{note}</div>}
    </div>
  );
}
export const Figures = ({ children }: { children: ReactNode }) =>
  <div className="grid grid-cols-[repeat(auto-fit,minmax(165px,1fr))] gap-x-5 gap-y-4 rounded-md bg-panel p-4 sm:p-5">{children}</div>;

export function Change({ v, inverse }: { v: number | null | undefined; inverse?: boolean }) {
  if (v == null) return <span className="text-muted">Sin comparación</span>;
  const good = inverse ? v <= 0 : v >= 0;
  return <span className={cx("inline-flex items-baseline gap-0.5 font-medium", good ? "text-good" : "text-bad")}>
    {v >= 0 ? <ArrowUp size={13} className="self-center" aria-hidden /> : <ArrowDown size={13} className="self-center" aria-hidden />}{delta(v)}</span>;
}

/** La forma lleva el significado: triángulo = atender, rombo = vigilar, círculo = bien, aro = informativo. */
const Shape = ({ tone }: { tone: Tone }) => (
  <svg aria-hidden width="10" height="10" viewBox="0 0 10 10" className="shrink-0">{tone === "bad" ? <path d="M5 .5 9.800 9.500H.2z" fill="currentColor" /> : tone === "warn" ? <path d="M5 0l5 5-5 5-5-5z" fill="currentColor" />
    : tone === "good" ? <circle cx="5" cy="5" r="4.500" fill="currentColor" /> : <circle cx="5" cy="5" r="3.500" fill="none" stroke="currentColor" strokeWidth="1.800" />}</svg>
);
const TONES = { good: "text-good", warn: "text-warn", bad: "text-bad", muted: "text-muted", real: "text-real", fc: "text-fc" };
export type Tone = keyof typeof TONES;
export const Tag = ({ tone = "muted", children }: { tone?: Tone; children: ReactNode }) =>
  <span className={cx("inline-flex items-baseline gap-1.5 whitespace-nowrap text-[13px] font-medium", TONES[tone])}>
    <Shape tone={tone} />{children}</span>;

export const RISK: Record<string, [Tone, string]> = { alto: ["bad", "Riesgo alto"], medio: ["warn", "Riesgo medio"], bajo: ["good", "Riesgo bajo"], sin_datos: ["muted", "Sin estimación"] };
export const PRIORITY: Record<string, [Tone, string]> = { critical: ["bad", "Crítica"], high: ["warn", "Alta"], medium: ["muted", "Media"], low: ["muted", "Baja"] };

export const Legend = ({ items }: { items: [string, string, ("line" | "band" | "bar" | "dash" | "dot")?][] }) => (
  <ul className="flex flex-wrap gap-x-4 gap-y-1 text-[13px] text-muted">
    {items.map(([c, t, k]) => <li key={t} className="flex items-center gap-1.5">
      {k === "dash" || k === "dot" || (c === "var(--fc)" && (!k || k === "line")) ? <span aria-hidden className={cx("w-5 border-t-2", k === "dot" ? "border-dotted" : "border-dashed")} style={{ borderColor: c }} /> : <span aria-hidden style={{ background: c, opacity: k === "band" ? 0.35 : 1 }} className={cx(k === "line" || !k ? "h-[3px] w-4 rounded-full" : "size-3 rounded-[3px]")} />}{t}</li>)}
  </ul>
);

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return <div className="rounded-sm border border-dashed border-line px-4 py-8 text-center"><p className="font-medium">{title}</p>{children && <div className="mx-auto mt-1 max-w-[60ch] text-muted">{children}</div>}</div>;
}

/** Carga, error y contenido de una consulta en un solo lugar. */
export function Load<T>({ q, h = 240, children }: { q: UseQueryResult<T>; h?: number; children: (d: T) => ReactNode }) {
  if (q.isError) return <div role="alert" className="rounded-sm border border-bad/50 p-4"><p className="font-medium text-bad">No se pudo cargar esta información</p>
    <p className="my-2 text-muted">{q.error.message}</p><Button onClick={() => q.refetch()}>Reintentar</Button></div>;
  if (!q.data) return <div role="status" aria-label="Cargando" className="animate-pulse rounded-sm bg-raised" style={{ height: h }} />;
  return <div className={cx("transition-opacity", q.isPlaceholderData && "opacity-60")}>{children(q.data)}</div>;
}

const plain = (s: string) => s.normalize("NFD").replace(/[\u0300-\u036f]/g, "").toLowerCase();

export function DataTable<T>({ cols, rows, name, size = 15, search, onRow, initial }: {
  cols: Col<T>[]; rows: T[]; name: string; size?: number; search?: boolean; onRow?: (r: T) => void; initial?: [string, 1 | -1];
}) {
  const [sort, setSort] = useState<[string, 1 | -1] | null>(initial ?? null);
  const [page, setPage] = useState(0);
  const [q, setQ] = useState("");
  const view = useMemo(() => {
    let v = rows;
    if (q) v = v.filter((r) => cols.some((c) => { const x = c.value(r); return typeof x === "string" && plain(x).includes(plain(q)); }));
    const c = sort && cols.find((x) => x.key === sort[0]);
    if (c) v = [...v].sort((a, b) => {
      const x = c.value(a), y = c.value(b);
      if (x == null || y == null) return x == null ? (y == null ? 0 : 1) : -1;
      return sort[1] * (typeof x === "number" && typeof y === "number" ? x - y : String(x).localeCompare(String(y), "es"));
    });
    return v;
  }, [rows, cols, q, sort]);
  const pages = Math.max(1, Math.ceil(view.length / size)), p = Math.min(page, pages - 1);
  const csv = () => {
    const esc = (v: unknown) => { let s = v == null ? "" : String(v); if (typeof v === "string" && /^[=+\-@\t\r]/.test(s)) s = `'${s}`; return `"${s.replaceAll('"', '""')}"`; };
    save(new Blob(["\ufeff" + [cols.map((c) => esc(c.label)), ...view.map((r) => cols.map((c) => esc(c.value(r))))].map((r) => r.join(",")).join("\r\n")], { type: "text/csv" }), `${name}.csv`);
  };
  return (
    <div>
      <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
        {search ? <label className="relative"><span className="sr-only">Buscar en la tabla</span><Search size={14} aria-hidden className="absolute left-2 top-2.5 text-muted" />
          <input value={q} onChange={(e) => { setQ(e.target.value); setPage(0); }} placeholder="Buscar" className="w-56 !pl-7" /></label> : <span />}
        <Button kind="ghost" onClick={csv} disabled={!view.length}><Download size={14} aria-hidden />Descargar CSV</Button>
      </div>
      {!view.length ? <Empty title={q ? "Ningún registro coincide con la búsqueda" : "Sin registros para estos filtros"} /> :
        <div className="overflow-x-auto">
          <table className="w-full border-collapse text-[12.5px] tracking-[-.01em]">
            <thead><tr className="border-b border-line text-muted">{cols.map((c) => (
              <th key={c.key} scope="col" aria-sort={sort?.[0] === c.key ? (sort[1] === 1 ? "ascending" : "descending") : "none"} className={cx("whitespace-nowrap px-1.5 py-1.5", c.right ? "text-right" : "text-left")}>
                <button type="button" className="inline-flex items-center gap-1 hover:text-ink" onClick={() => { setSort(sort?.[0] === c.key ? [c.key, sort[1] === 1 ? -1 : 1] : [c.key, c.right ? -1 : 1]); setPage(0); }}>
                  {c.label}{sort?.[0] === c.key && (sort[1] === 1 ? <ArrowUp size={12} aria-hidden /> : <ArrowDown size={12} aria-hidden />)}</button></th>))}</tr></thead>
            <tbody>{view.slice(p * size, (p + 1) * size).map((r, i) => (
              <tr key={i} onClick={onRow && (() => onRow(r))} className={cx("border-b border-line/60 hover:bg-raised", onRow && "cursor-pointer")}>
                {cols.map((c, j) => { const v = c.render ? c.render(r) : c.value(r) ?? "–";
                  return <td key={c.key} className={cx("px-1.5 py-1.5", c.right && "whitespace-nowrap text-right", !c.right && j === 0 && "min-w-32")}>{onRow && j === 0 ? <button type="button" className="text-left text-real underline-offset-2 hover:underline">{v}</button> : v}</td>; })}</tr>))}</tbody>
          </table>
        </div>}
      {pages > 1 && <Pager page={p} pages={pages} total={view.length} onPage={setPage} />}
    </div>
  );
}

export const Pager = ({ page, pages, total, onPage }: { page: number; pages: number; total: number; onPage: (p: number) => void }) => (
  <nav aria-label="Paginación" className="mt-2 flex items-center justify-between text-[13px] text-muted">
    <span>{num(total)} registros, página {num(page + 1)} de {num(pages)}</span>
    <span className="flex gap-2"><Button disabled={page === 0} onClick={() => onPage(page - 1)}>Anterior</Button><Button disabled={page >= pages - 1} onClick={() => onPage(page + 1)}>Siguiente</Button></span>
  </nav>
);

export const Field = ({ label, children, hint }: { label: string; children: ReactNode; hint?: string }) =>
  <label className="flex flex-col gap-1 text-[13px]"><span className="text-muted">{label}</span>{children}{hint && <span className="text-muted">{hint}</span>}</label>;

export const Msg = ({ error, ok }: { error?: Error | null; ok?: ReactNode }) =>
  error ? <p role="alert" className="flex items-baseline gap-2 font-semibold text-bad"><Shape tone="bad" />{error.message}</p> : ok ? <p role="status" className="text-good">{ok}</p> : null;
