"use client";
import { keepPreviousData, useQuery, useQueryClient } from "@tanstack/react-query";
import { Bell, Boxes, ChevronDown, CircleDollarSign, Database, FileText, FlaskConical, Gauge, Goal, LogOut, Menu, Moon, ShoppingBasket, SlidersHorizontal, Sun, TrendingUp, Users, X, ChartColumn } from "lucide-react";
import Link from "next/link";
import { usePathname, useRouter, useSearchParams } from "next/navigation";
import { createContext, useContext, useEffect, useMemo, useRef, useState, type ReactNode } from "react";
import { get, send, type Params } from "@/lib/api";
import { day, setCurrency, shift } from "@/lib/format";
import { toggleTheme, useTheme } from "./chart";
import { Button, cx } from "./ui";

export type Me = { id: number; name: string; email: string; role: string; permissions: string[]; branch_ids: number[] | null; as_of: string | null;
  company: { id: number; name: string; industry: string; currency: string; is_synthetic: boolean }; companies: { id: number; name: string }[] };
export type Item = { id: number; name: string; category_id?: number };
type State = { me: Me; branches: Item[]; products: Item[]; categories: Item[]; from: string; to: string; f: { branch_ids: number[]; product_ids: number[]; category_ids: number[] };
  params: Params; scope: Params; set: (p: Record<string, string | number[] | null>) => void; can: (p: string) => boolean };

const Ctx = createContext<State | null>(null);
export const useApp = () => useContext(Ctx)!;
/** Consulta con los filtros globales. `dates: false` para vistas a futuro, que no dependen del periodo histórico. */
export function useData<T>(path: string, extra: Params = {}, o: { dates?: boolean; enabled?: boolean } = {}) {
  const a = useApp(), p = { ...(o.dates === false ? a.scope : a.params), ...extra };
  return useQuery<T>({ queryKey: [path, a.me.company.id, p], queryFn: () => get<T>(path, p), enabled: o.enabled ?? true, placeholderData: keepPreviousData });
}

const NAV: [string, [string, string, typeof Gauge, string][]][] = [
  ["Dirección", [["/", "Centro de mando", Gauge, "analytics.view"], ["/metas", "Metas", Goal, "analytics.view"], ["/alertas", "Alertas", Bell, "analytics.view"]]],
  ["Análisis", [["/ventas", "Ventas", ChartColumn, "analytics.view"], ["/pronostico", "Pronóstico de ventas", TrendingUp, "analytics.view"], ["/demanda", "Demanda", ShoppingBasket, "analytics.view"],
    ["/inventario", "Inventario", Boxes, "inventory.view"], ["/rentabilidad", "Rentabilidad", CircleDollarSign, "profitability.view"], ["/escenarios", "Escenarios", SlidersHorizontal, "scenarios.run"]]],
  ["Gestión", [["/reportes", "Reportes", FileText, "reports.export"], ["/datos", "Datos", Database, "data.import"], ["/modelos", "Modelos", FlaskConical, "models.view"], ["/usuarios", "Usuarios", Users, "users.manage"]]],
];
const NO_FILTERS = ["/datos", "/modelos", "/usuarios"], NO_DATES = ["/", "/metas", "/alertas", "/pronostico", "/demanda", "/inventario", "/escenarios"];
const ids = (s: string | null) => (s ? s.split(",").map(Number).filter(Number.isInteger) : []);

export default function Shell({ children }: { children: ReactNode }) {
  const sp = useSearchParams(), path = usePathname(), router = useRouter(), qc = useQueryClient(), theme = useTheme();
  const [menu, setMenu] = useState(false);
  const me = useQuery<Me>({ queryKey: ["me"], queryFn: () => get("/auth/me"), staleTime: Infinity });
  const cid = me.data?.company.id;
  const br = useQuery<Item[]>({ queryKey: ["branches", cid], queryFn: () => get("/branches"), enabled: !!cid });
  const pr = useQuery<{ items: Item[] }>({ queryKey: ["products", cid], queryFn: () => get("/products", { size: 500 }), enabled: !!cid });
  const ca = useQuery<Item[]>({ queryKey: ["categories", cid], queryFn: () => get("/categories"), enabled: !!cid });
  const unauth = me.isError && "status" in me.error && me.error.status === 401;
  useEffect(() => { if (unauth) router.replace("/login"); }, [unauth, router]);
  useEffect(() => setMenu(false), [path]);

  const state = useMemo<State | null>(() => {
    if (!me.data || !br.data || !pr.data || !ca.data) return null;
    setCurrency(me.data.company.currency);
    const to = sp.get("al") ?? me.data.as_of ?? new Date().toISOString().slice(0, 10), from = sp.get("del") ?? shift(to, -89);
    const f = { branch_ids: ids(sp.get("suc")), product_ids: ids(sp.get("prod")), category_ids: ids(sp.get("cat")) };
    return { me: me.data, branches: br.data, products: pr.data.items, categories: ca.data, from, to, f, scope: f, params: { date_from: from, date_to: to, ...f },
      set: (p) => { const n = new URLSearchParams(sp); for (const [k, v] of Object.entries(p)) { const s = Array.isArray(v) ? v.join(",") : v; if (s) n.set(k, s); else n.delete(k); } router.replace(`${path}?${n}`, { scroll: false }); },
      can: (p) => me.data.permissions.includes(p) };
  }, [me.data, br.data, pr.data, ca.data, sp, path, router]);

  if (me.isError && !unauth) return <main className="p-10"><h1>No hay conexión con el servicio</h1><p className="my-3 text-muted">{me.error.message}</p><Button onClick={() => me.refetch()}>Reintentar</Button></main>;
  if (!state) return <main role="status" className="p-10 text-muted">Cargando la plataforma…</main>;
  const query = sp.toString(), href = (p: string) => (query ? `${p}?${query}` : p);
  const logout = async () => { try { await send("/auth/logout"); } finally { sessionStorage.removeItem("hz-company"); qc.clear(); router.replace("/login"); } };
  const allowed = NAV.flatMap((g) => g[1]).find((n) => n[0] === path)?.[3];

  return (
    <Ctx.Provider value={state}>
      <a href="#contenido" className="sr-only focus:not-sr-only focus:absolute focus:z-50 focus:bg-panel focus:p-2">Ir al contenido</a>
      <div className="flex min-h-screen">
        <aside className={cx("side fixed inset-y-0 left-0 z-40 flex w-56 flex-col overflow-y-auto lg:sticky lg:top-0 lg:h-screen", !menu && "max-lg:hidden")}>
          <div className="flex items-center justify-between px-4 pb-3 pt-4">
            <span className="flex items-center gap-2 text-lg font-semibold"><Mark />Antela</span>
            <Button kind="ghost" className="lg:hidden" aria-label="Cerrar menú" onClick={() => setMenu(false)}><X size={18} /></Button>
          </div>
          <nav aria-label="Principal" className="flex-1 px-2">
            {NAV.map(([g, items]) => { const v = items.filter((i) => state.can(i[3])); return v.length > 0 && (
              <div key={g} className="mb-4"><p className="px-2 pb-1 text-[13px] text-muted">{g}</p>
                {v.map(([p, t, Icon]) => <Link key={p} href={href(p)} aria-current={path === p ? "page" : undefined}
                  className={cx("flex min-h-9 items-center gap-2.5 rounded-[6px] px-2.5", path === p ? "bg-raised font-semibold text-ink shadow-[inset_3px_0_0_var(--real)]" : "text-muted hover:bg-raised/60 hover:text-ink")}><Icon size={16} aria-hidden />{t}</Link>)}</div>); })}
          </nav>
          <div className="border-t border-line p-3 text-[13px]">
            <p className="font-medium">{state.me.name}</p><p className="truncate text-muted">{state.me.email}</p>
            <div className="-ml-2 mt-1 flex"><Button kind="ghost" onClick={toggleTheme}>{theme === "light" ? <Moon size={15} aria-hidden /> : <Sun size={15} aria-hidden />}{theme === "light" ? "Oscuro" : "Claro"}</Button>
              <Button kind="ghost" onClick={logout}><LogOut size={15} aria-hidden />Salir</Button></div>
          </div>
        </aside>
        <div className="min-w-0 flex-1">
          <header className="sticky top-0 z-30 border-b border-line bg-canvas px-4 py-2.5 lg:px-6">
            <div className="flex flex-wrap items-center gap-x-3 gap-y-2">
              <Button kind="ghost" className="lg:hidden" aria-label="Abrir menú" onClick={() => setMenu(true)}><Menu size={18} /></Button>
              {!NO_FILTERS.includes(path) && <Filters dates={!NO_DATES.includes(path)} />}
              <div className="ml-auto text-right text-[13px]">
                {state.me.companies.length > 1 ? <select aria-label="Empresa" value={state.me.company.id} onChange={(e) => { sessionStorage.setItem("hz-company", e.target.value); qc.clear(); location.assign("/"); }}>
                  {state.me.companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select> : <p className="font-medium">{state.me.company.name}</p>}
                <p className="text-muted">{state.me.as_of ? `Datos al ${day(state.me.as_of, true)}` : "Sin datos cargados"}</p>
              </div>
            </div>
          </header>
          <main id="contenido" className="mx-auto max-w-[1560px] p-4 lg:p-6">
            {allowed && !state.can(allowed) ? <><h1>Sin acceso</h1><p className="mt-2 text-muted">Su perfil no incluye este módulo. Solicite el permiso a la administración de su empresa.</p></> : children}
          </main>
        </div>
      </div>
    </Ctx.Provider>
  );
}

/** Marca Antela: el trazo pleno es el presente; el gris, lo que viene. */
export const Mark = ({ size = 24 }: { size?: number }) => <svg width={size} height={size} viewBox="0 0 24 24" aria-hidden><path d="M2 21 9 3h4L6 21z" fill="var(--real)" /><path d="M11 3h4l7 18h-4z" fill="var(--fc)" /></svg>;

function Filters({ dates }: { dates: boolean }) {
  const a = useApp(), any = a.f.branch_ids.length || a.f.product_ids.length || a.f.category_ids.length;
  const asof = a.me.as_of ?? a.to, preset = (n: number) => a.set({ del: shift(asof, 1 - n), al: asof });
  return (
    <div className="flex flex-wrap items-center gap-2" role="group" aria-label="Filtros">
      <Multi label="Sucursales" items={a.branches} value={a.f.branch_ids} onChange={(v) => a.set({ suc: v })} />
      <Multi label="Categorías" items={a.categories} value={a.f.category_ids} onChange={(v) => a.set({ cat: v })} />
      <Multi label="Productos" items={a.products} value={a.f.product_ids} onChange={(v) => a.set({ prod: v })} />
      {dates && <>
        <select aria-label="Periodo rápido" value="" onChange={(e) => e.target.value === "m" ? a.set({ del: `${asof.slice(0, 8)}01`, al: asof }) : preset(+e.target.value)}>
          <option value="" disabled>Periodo</option><option value="7">Últimos 7 días</option><option value="30">Últimos 30 días</option><option value="90">Últimos 90 días</option><option value="365">Últimos 12 meses</option><option value="m">Mes en curso</option></select>
        <input type="date" aria-label="Desde" value={a.from} max={a.to} onChange={(e) => e.target.value && a.set({ del: e.target.value })} />
        <input type="date" aria-label="Hasta" value={a.to} min={a.from} max={asof} onChange={(e) => e.target.value && a.set({ al: e.target.value })} /></>}
      {any ? <Button kind="ghost" onClick={() => a.set({ suc: null, cat: null, prod: null })}><X size={14} aria-hidden />Quitar filtros</Button> : null}
    </div>
  );
}

function Multi({ label, items, value: applied, onChange: apply }: { label: string; items: Item[]; value: number[]; onChange: (v: number[]) => void }) {
  // La selección se refleja al instante; la dirección se actualiza después y volvería a la anterior con dos clics rápidos.
  const [value, setValue] = useState(applied), key = applied.join();
  useEffect(() => setValue(key ? key.split(",").map(Number) : []), [key]);
  const onChange = (v: number[]) => { setValue(v); apply(v); };
  const [open, setOpen] = useState(false), [q, setQ] = useState(""), ref = useRef<HTMLDivElement>(null);
  useEffect(() => {
    if (!open) return;
    const out = (e: PointerEvent) => { if (!ref.current?.contains(e.target as Node)) setOpen(false); };
    const key = (e: KeyboardEvent) => { if (e.key === "Escape") setOpen(false); };
    addEventListener("pointerdown", out); addEventListener("keydown", key);
    return () => { removeEventListener("pointerdown", out); removeEventListener("keydown", key); };
  }, [open]);
  const text = value.length === 0 ? label : value.length === 1 ? items.find((i) => i.id === value[0])?.name ?? label : `${label}: ${value.length}`;
  return (
    <div ref={ref} className="relative">
      <Button aria-expanded={open} onClick={() => setOpen(!open)} className={cx(value.length > 0 && "!border-focus")}>{text}<ChevronDown size={14} aria-hidden /></Button>
      {open && <div className="absolute left-0 top-full z-50 mt-1 w-64 rounded-[14px] border border-line bg-panel p-2 shadow-xl">
        {items.length > 8 && <input autoFocus aria-label={`Buscar en ${label}`} placeholder="Buscar" value={q} onChange={(e) => setQ(e.target.value)} className="mb-2 w-full" />}
        <div className="max-h-64 overflow-y-auto">{items.filter((i) => i.name.toLowerCase().includes(q.toLowerCase())).map((i) => (
          <label key={i.id} className="flex min-h-8 cursor-pointer items-center gap-2 rounded-sm px-1.5 hover:bg-raised">
            <input type="checkbox" checked={value.includes(i.id)} onChange={(e) => onChange(e.target.checked ? [...value, i.id] : value.filter((x) => x !== i.id))} />{i.name}</label>))}</div>
        {value.length > 0 && <Button kind="ghost" className="mt-1" onClick={() => onChange([])}>Quitar selección</Button>}
      </div>}
    </div>
  );
}
