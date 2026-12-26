export class ApiError extends Error {
  constructor(public status: number, message: string) { super(message); }
}

export type Params = Record<string, string | number | boolean | null | undefined | (string | number)[]>;

export function qs(p: Params = {}) {
  const q = new URLSearchParams();
  for (const [k, v] of Object.entries(p)) {
    if (Array.isArray(v)) v.forEach((x) => q.append(k, String(x)));
    else if (v !== null && v !== undefined && v !== "") q.set(k, String(v));
  }
  const s = q.toString();
  return s ? `?${s}` : "";
}

export function companyId() { return typeof window === "undefined" ? null : sessionStorage.getItem("hz-company"); }

async function raw(path: string, init: RequestInit = {}) {
  const headers = new Headers(init.headers);
  headers.set("X-Requested-With", "horizonte");
  const c = companyId();
  if (c) headers.set("X-Company-Id", c);
  if (init.body && !(init.body instanceof FormData)) headers.set("Content-Type", "application/json");
  let r: Response;
  try { r = await fetch(`/api/v1${path}`, { ...init, headers }); }
  catch { throw new ApiError(0, "Antela está apagada. Dé doble clic en «Abrir Antela» y vuelva a intentarlo."); }
  if (!r.ok) {
    let d: unknown;
    try { d = (await r.json()).detail; } catch { /* respuesta sin JSON */ }
    const msg = typeof d === "string" ? d
      : Array.isArray(d) ? `Datos no válidos: ${d.map((x) => `${x.loc?.at(-1)}: ${x.msg}`).join("; ")}`
      : r.status >= 500 ? "Antela no pudo completar la operación. Dé doble clic en «Abrir Antela» y vuelva a intentarlo." : `Error ${r.status}`;
    if (r.status === 401 && !path.startsWith("/auth/") && location.pathname !== "/login") location.assign("/login");
    throw new ApiError(r.status, msg);
  }
  return r;
}

export const get = async <T,>(path: string, p?: Params): Promise<T> => (await raw(path + qs(p))).json();
export const send = async <T,>(path: string, body?: unknown, method = "POST"): Promise<T> =>
  (await raw(path, { method, body: body instanceof FormData ? body : body === undefined ? undefined : JSON.stringify(body) })).json();

export function save(blob: Blob, name: string) {
  const a = document.createElement("a");
  a.href = URL.createObjectURL(blob);
  a.download = name;
  a.click();
  setTimeout(() => URL.revokeObjectURL(a.href), 1000);
}
export async function download(path: string, body?: unknown) {
  const r = await raw(path, body === undefined ? {} : { method: "POST", body: JSON.stringify(body) });
  save(await r.blob(), /filename="(.+?)"/.exec(r.headers.get("content-disposition") ?? "")?.[1] ?? "reporte");
}
