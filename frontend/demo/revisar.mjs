/**
 * Comprueba que la demostración conteste lo mismo que la API en las consultas al azar que guardó `capturar.py`.
 *
 * Uso, desde `frontend/`: node demo/revisar.mjs
 */
import { readFileSync } from "node:fs";
import path from "node:path";
import { fuente, responder } from "./servidor.ts";

const leer = (f) => JSON.parse(readFileSync(path.join(import.meta.dirname, f), "utf8"));
fuente.leer = async (f) => leer(path.join("datos", f));

/** Diferencias entre dos respuestas; los números se comparan con siete cifras porque la grabación los redondea a nueve. */
function distinto(a, b, donde = "") {
  if (typeof a === "number" && typeof b === "number") return Math.abs(a - b) <= 1e-7 * Math.max(1, Math.abs(a), Math.abs(b)) ? null : `${donde}: ${a} / ${b}`;
  if (a === null || b === null || typeof a !== "object" || typeof b !== "object") return a === b ? null : `${donde}: ${JSON.stringify(a)} / ${JSON.stringify(b)}`;
  for (const k of new Set([...Object.keys(a), ...Object.keys(b)])) { const d = distinto(a[k], b[k], `${donde}.${k}`); if (d) return d; }
  return null;
}
const VENTAS = ["sale_date", "branch", "sku", "product", "units_sold", "discount_amount", "net_sales", "is_stockout"];

let fallas = 0;
const casos = leer("casos.json");
for (const [metodo, clave, cuerpo, esperada] of casos) {
  const [ruta, consulta = ""] = clave.split("?"), q = new URLSearchParams(consulta);
  if (ruta === "/sales") esperada.items = esperada.items.map((x) => Object.fromEntries(VENTAS.map((k) => [k, x[k]])));
  const r = JSON.parse(JSON.stringify((await responder(metodo, ruta, q, cuerpo)) ?? null)), d = distinto(r, esperada);
  if (d && ++fallas <= 5) console.log("DISTINTA", clave, JSON.stringify(cuerpo), d);
}
console.log(fallas ? `${fallas} de ${casos.length} respuestas distintas` : `Las ${casos.length} respuestas coinciden`);
process.exit(fallas ? 1 : 0);
