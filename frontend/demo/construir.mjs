/**
 * Construye la demostración web en `demo/salida`: la misma interfaz, sin servidor, con las respuestas de `capturar.py`.
 *
 * Uso, desde `frontend/`: node demo/construir.mjs   (BASE=/plataforma-inteligencia-negocios por omisión)
 * Copia el código a `.demo`, cambia lo mínimo y exporta páginas estáticas. No modifica `src`.
 */
import { spawnSync } from "node:child_process";
import { cpSync, existsSync, readdirSync, readFileSync, renameSync, rmSync, writeFileSync } from "node:fs";
import path from "node:path";

const AQUI = import.meta.dirname, WEB = path.join(AQUI, ".."), TMP = path.join(WEB, ".demo"), SALIDA = path.join(AQUI, "salida"), DATOS = path.join(AQUI, "datos");
const BASE = process.env.BASE ?? "/plataforma-inteligencia-negocios", REPO = "https://github.com/nargyzcornejo1975-max/plataforma-inteligencia-negocios";
if (!existsSync(DATOS)) throw new Error("Faltan los datos: ejecute antes demo/capturar.py");

rmSync(TMP, { recursive: true, force: true });
for (const f of ["src", "package.json", "tsconfig.json", "postcss.config.mjs"]) cpSync(path.join(WEB, f), path.join(TMP, f), { recursive: true });
const en = (f) => path.join(TMP, "src", f);
function cambiar(f, ...cambios) {
  let t = readFileSync(en(f), "utf8").replaceAll("\r\n", "\n");
  for (const [a, b] of cambios) {
    if (!t.includes(a)) throw new Error(`${f}: no se encontró "${a}"`);
    t = t.replaceAll(a, () => b);
  }
  writeFileSync(en(f), t);
}

cpSync(path.join(AQUI, "servidor.ts"), en("lib/servidor.ts"));
cambiar("lib/api.ts",
  ["export class ApiError", 'import { servidor } from "./servidor";\n\nexport class ApiError'],
  ["await fetch(`/api/v1${path}`,", "await servidor(path,"],
  ["Antela está apagada. Dé doble clic en «Abrir Antela» y vuelva a intentarlo.", "No se pudieron cargar los datos. Revise su conexión y vuelva a intentarlo."],
  ['    if (r.status === 401 && !path.startsWith("/auth/") && location.pathname !== "/login") location.assign("/login");\n', ""]);
// Las respuestas se grabaron con un filtro a la vez y periodos fijos: elegir otro filtro sustituye al anterior.
// Sin servidor no hay nada que pedir al filtrar, así que la dirección cambia al instante.
cambiar("components/shell.tsx",
  ["const n = new URLSearchParams(sp); for (const [k, v] of Object.entries(p)) { const s = Array.isArray(v) ? v.join(\",\") : v;",
    "const n = new URLSearchParams(window.location.search); for (const [k, v] of Object.entries(p)) { if (Array.isArray(v)) for (const x of [\"suc\", \"cat\", \"prod\"]) n.delete(x); const s = Array.isArray(v) ? v.slice(-1).join() : v;"],
  ["router.replace(`${path}?${n}`, { scroll: false }); },", 'window.history.replaceState(null, "", n.size ? `${window.location.pathname}?${n}` : window.location.pathname); },'],
  ['<input type="date"', '<input type="date" disabled title="En la demostración use los periodos de la lista"'],
  ['        <div className="min-w-0 flex-1">\n', `        <div className="min-w-0 flex-1">\n          <p className="border-b border-line bg-panel px-4 py-2 text-[13px] lg:px-6">Demostración con datos sintéticos y un filtro a la vez. Los cambios solo los ve usted y se borran al recargar. <a className="underline" href="${REPO}">Ver el código en GitHub</a></p>\n`]);
cambiar("app/login/page.tsx",
  ["<h1>Iniciar sesión</h1>", '<h1>Demostración</h1>\n        <p className="text-muted">Entra como administración de una cafetería ficticia. No necesita contraseña.</p>'],
  ['        <Field label="Correo"><input name="email" type="email" autoComplete="username" required autoFocus /></Field>\n', ""],
  ['        <Field label="Contraseña"><input name="password" type="password" autoComplete="current-password" required /></Field>\n', ""],
  ['import { Button, Field, Msg }', "import { Button, Msg }"],
  ['{busy ? "Iniciando sesión…" : "Iniciar sesión"}', '{busy ? "Entrando…" : "Entrar"}']);
writeFileSync(path.join(TMP, "next.config.ts"), `import path from "node:path";\nimport type { NextConfig } from "next";\nconst config: NextConfig = { output: "export", basePath: ${JSON.stringify(BASE)}, images: { unoptimized: true }, turbopack: { root: path.join(__dirname, "..") } };\nexport default config;\n`);

const r = spawnSync(process.execPath, [path.join(WEB, "node_modules/next/dist/bin/next"), "build"], { cwd: TMP, stdio: "inherit", env: { ...process.env, NEXT_PUBLIC_BASE: BASE, NEXT_TELEMETRY_DISABLED: "1" } });
if (r.status) process.exit(r.status);
rmSync(SALIDA, { recursive: true, force: true });
cpSync(path.join(TMP, "out"), SALIDA, { recursive: true });
cpSync(DATOS, path.join(SALIDA, "datos"), { recursive: true });
// En Windows, Next.js guarda la precarga como carpetas (__next.a/b.txt), pero el navegador la pide con puntos (__next.a.b.txt).
for (const f of readdirSync(SALIDA, { recursive: true, withFileTypes: true }).filter((x) => x.isFile())) {
  const partes = path.relative(SALIDA, path.join(f.parentPath, f.name)).split(path.sep), i = partes.findIndex((p) => p.startsWith("__next."));
  if (i >= 0 && i < partes.length - 1) renameSync(path.join(SALIDA, ...partes), path.join(SALIDA, ...partes.slice(0, i), partes.slice(i).join(".")));
}
writeFileSync(path.join(SALIDA, ".nojekyll"), "");   // GitHub Pages ignora las carpetas que empiezan con _ sin este archivo
rmSync(TMP, { recursive: true, force: true });
console.log("Demostración lista en demo/salida");
