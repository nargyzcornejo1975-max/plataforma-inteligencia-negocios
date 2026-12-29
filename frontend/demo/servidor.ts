/**
 * Contesta en el navegador lo que contestaría la API, con las respuestas que guardó `capturar.py`.
 * El detalle de ventas y los escenarios se calculan aquí con las mismas reglas del servidor; `revisar.mjs` lo comprueba caso por caso.
 */
/* eslint-disable @typescript-eslint/no-explicit-any */
type Json = any;
interface Ventas { hasta: string; dia: number[]; sucursal: number[]; producto: number[]; unidades: number[]; descuento: number[]; neto: number[]; agotado: number[] }

const BASE = process.env.NEXT_PUBLIC_BASE ?? "", PARTES = 256;
/** De dónde se leen los archivos. Las pruebas lo cambian para leer del disco. */
export const fuente = { leer: async (archivo: string): Promise<Json> => {
  const r = await fetch(`${BASE}/datos/${archivo}`);
  if (!r.ok) throw new Error(String(r.status));
  return r.json();
} };
const leidos = new Map<string, Promise<Json>>();
const leer = (archivo: string) => {
  if (!leidos.has(archivo)) leidos.set(archivo, fuente.leer(archivo).catch((e: unknown) => { leidos.delete(archivo); throw e; }));
  return leidos.get(archivo)!;
};
const normal = (ruta: string, q: [string, string][]) => {
  const p = q.filter(([, v]) => v !== "").sort((a, b) => (a[0] < b[0] ? -1 : a[0] > b[0] ? 1 : a[1] < b[1] ? -1 : a[1] > b[1] ? 1 : 0));
  return ruta + (p.length ? "?" + p.map(([k, v]) => `${k}=${v}`).join("&") : "");
};
async function guardada(clave: string): Promise<Json> {
  let h = 2166136261;
  for (const b of new TextEncoder().encode(clave)) h = Math.imul(h ^ b, 16777619) >>> 0;
  return (await leer(`r/${h % PARTES}.json`))[clave];
}

// Lo que cambia quien visita vive en la memoria de su página y se pierde al recargar.
const alertas = new Map<number, string>(), escenarios: Json[] = [], reportes: Json[] = [];
const activa = (s: string) => s === "open" || s === "in_progress";
const estado = (a: Json) => (alertas.has(a.id) ? { ...a, status: alertas.get(a.id) } : a);

async function detalle(q: URLSearchParams): Promise<Json> {
  const dias = (s: string) => Date.parse(`${s}T00:00:00Z`) / 864e5, desde = q.get("date_from")!, ids = (k: string) => new Set(q.getAll(k).map(Number));
  const corto: Ventas = await leer("ventas-90.json"), hasta = dias(corto.hasta), n = hasta - dias(desde), v: Ventas = n < 90 ? corto : await leer("ventas-365.json");
  const sucursales = new Map<number, string>((await guardada("/branches")).map((b: Json) => [b.id, b.name]));
  const productos = new Map<number, Json>((await guardada("/products?size=500")).items.map((p: Json) => [p.id, p]));
  const bs = ids("branch_ids"), ps = ids("product_ids"), cs = ids("category_ids"), filas: number[] = [];
  for (let i = 0; i < v.dia.length; i++) if (v.dia[i] <= n && (!bs.size || bs.has(v.sucursal[i])) && (!ps.size || ps.has(v.producto[i])) && (!cs.size || cs.has(productos.get(v.producto[i]).category_id))) filas.push(i);
  const campo: Record<string, (i: number) => string | number> = { sale_date: (i) => -v.dia[i], branch: (i) => sucursales.get(v.sucursal[i])!, product: (i) => productos.get(v.producto[i]).name, units_sold: (i) => v.unidades[i], discount_amount: (i) => v.descuento[i], net_sales: (i) => v.neto[i] };
  const por = campo[q.get("sort") ?? "sale_date"], signo = q.get("desc") === "false" ? 1 : -1, orden = (a: string | number, b: string | number) => (a < b ? -1 : a > b ? 1 : 0);
  filas.sort((a, b) => signo * orden(por(a), por(b)) || v.sucursal[a] - v.sucursal[b] || v.producto[a] - v.producto[b] || v.dia[b] - v.dia[a]);
  const page = Number(q.get("page") ?? 1), size = Number(q.get("size") ?? 50), agotado = new Set(v.agotado);
  return { total: filas.length, page, size, items: filas.slice((page - 1) * size, page * size).map((i) => { const p = productos.get(v.producto[i]); return {
    sale_date: new Date((hasta - v.dia[i]) * 864e5).toISOString().slice(0, 10), branch: sucursales.get(v.sucursal[i]), sku: p.sku, product: p.name, units_sold: v.unidades[i], discount_amount: v.descuento[i], net_sales: v.neto[i], is_stockout: agotado.has(i) }; }) };
}

async function simular(x: Json): Promise<Json> {
  const ids = (["branch_ids", "category_ids", "product_ids"] as const).flatMap((k) => (x[k] ?? []).map((i: number): [string, string] => [k, String(i)]));
  const base = await guardada(normal("/scenarios/simulate", [["horizon", String(x.horizon)], ...ids]));
  if (!base) return undefined;
  const precio = (1 + x.price_pct / 100) * (1 - x.discount_pct / 100);
  const volumen = precio ** x.elasticity * (1 + x.growth_pct / 100) * (1 + x.hours_pct / 100) ** (x.hours_elasticity ?? 0.5);
  const rows = base.rows.map((r: Json) => {
    const demanda = r.base_units * volumen, tope = x.supply_pct == null ? demanda : (r.base_units * x.supply_pct) / 100, unidades = Math.min(demanda, tope), k = r.base_units ? unidades / r.base_units : 0;
    const revenue = r.base_revenue * k * precio, costo = (r.base_revenue - r.base_margin) * k * (1 + x.cost_pct / 100);
    return { id: r.id, name: r.name, base_revenue: r.base_revenue, base_units: r.base_units, base_margin: r.base_margin, demand_units: demanda, units: unidades, lost_units: demanda - unidades, revenue, margin: revenue - costo };
  });
  const total: Json = {};
  for (const k of ["base_revenue", "base_units", "base_margin", "demand_units", "units", "lost_units", "revenue", "margin"]) total[k] = rows.reduce((s: number, r: Json) => s + r[k], 0);
  total.promo_budget = x.promo_budget;
  total.margin_after_promo = total.margin - x.promo_budget;
  if (x.target) Object.assign(total, { target: x.target, attainment_pct: (100 * total.revenue) / x.target, base_attainment_pct: (100 * total.base_revenue) / x.target });
  if (x.name) escenarios.unshift({ id: 1e6 + escenarios.length, name: x.name, inputs: x, results: total, created_at: new Date().toISOString() });
  const { name: _n, branch_ids: _b, category_ids: _c, product_ids: _p, ...supuestos } = x;
  return { ...base, rows, total, assumptions: { ...base.assumptions, ...supuestos } };
}

/** La respuesta de la API, o undefined si esa consulta no está en la demostración. */
export async function responder(metodo: string, ruta: string, q: URLSearchParams, cuerpo?: Json): Promise<Json> {
  if (metodo === "POST" && ruta.startsWith("/auth/")) return { ok: true };
  if (metodo === "POST" && ruta === "/scenarios/simulate") return simular(cuerpo);
  if (metodo === "PATCH" && ruta.startsWith("/alerts/")) { alertas.set(Number(ruta.slice(8)), cuerpo.status); return { ok: true }; }
  if (metodo !== "GET") return undefined;
  if (ruta === "/sales") return detalle(q);
  if (ruta === "/alerts") {
    const todas = q.get("status") === "all", c = new URLSearchParams(q);
    c.set("status", "all");
    return ((await guardada(normal(ruta, [...c]))) as Json[] | undefined)?.map(estado).filter((a) => todas || activa(a.status));
  }
  // La precisión se mide por sucursal: el sistema tampoco le aplica los filtros de producto y categoría.
  if (ruta === "/forecasts/accuracy") { q = new URLSearchParams(q); q.delete("product_ids"); q.delete("category_ids"); }
  const r = await guardada(normal(ruta, [...q]));
  if (!r) return undefined;
  if (ruta === "/dashboard" && alertas.size) {
    const abiertas = await responder("GET", "/alerts", new URLSearchParams([["status", "active"], ...q.getAll("branch_ids").map((b) => ["branch_ids", b])])) as Json[], alert_counts: Record<string, number> = {};
    for (const a of abiertas) alert_counts[a.priority] = (alert_counts[a.priority] ?? 0) + 1;
    return { ...r, alerts: abiertas.slice(0, 5), alert_counts };
  }
  if (ruta === "/scenarios") return [...escenarios, ...r];
  if (ruta === "/reports") return { ...r, history: [...reportes, ...r.history] };
  return r;
}

const json = (x: unknown, status = 200) => new Response(JSON.stringify(x), { status, headers: { "Content-Type": "application/json" } });
const no = (detail: string) => json({ detail }, 409);
async function archivo(nombre: string, comoSeLlama: string) {
  const r = await fetch(`${BASE}/datos/archivos/${nombre}`);
  return r.ok ? new Response(await r.blob(), { headers: { "Content-Disposition": `attachment; filename="${comoSeLlama}"` } }) : no("No se pudo descargar el archivo. Revise su conexión.");
}
/** Sustituye a `fetch`: misma firma y mismas respuestas que la API. */
export async function servidor(destino: string, init: RequestInit = {}): Promise<Response> {
  const [ruta, consulta = ""] = destino.split("?"), metodo = init.method ?? "GET", cuerpo = typeof init.body === "string" ? JSON.parse(init.body) : undefined;
  if (ruta.startsWith("/data/template/")) return archivo(`plantilla_${ruta.slice(15)}.xlsx`, `plantilla_${ruta.slice(15)}.xlsx`);
  if (ruta === "/reports/generate") {
    const yo = await guardada("/auth/me"), desde = new Date(Date.parse(yo.as_of) - 89 * 864e5).toISOString().slice(0, 10);
    if (cuerpo.date_from !== desde || cuerpo.date_to !== yo.as_of || cuerpo.branch_ids.length + cuerpo.category_ids.length + cuerpo.product_ids.length) return no("En la demostración los reportes cubren los últimos 90 días de toda la empresa. Quite los filtros y elija ese periodo.");
    const r = await archivo(`${cuerpo.kind}.${cuerpo.format}`, `${cuerpo.kind}_${desde}_${yo.as_of}.${cuerpo.format}`);
    if (r.ok) reportes.unshift({ id: 1e6 + reportes.length, kind: cuerpo.kind, format: cuerpo.format, created_at: new Date().toISOString(), author: yo.name });
    return r;
  }
  const r = await responder(metodo, ruta, new URLSearchParams(consulta), cuerpo);
  if (r !== undefined) return json(r);
  return no(metodo === "GET" ? "Esta combinación no está incluida en la demostración. Pruebe con un solo filtro." : "Esta acción no está disponible en la demostración. El sistema completo está en GitHub.");
}
