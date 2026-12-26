import { existsSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import type { Page } from "@playwright/test";

/** La clave de demostración se lee del entorno o de .env; nunca se escribe en las pruebas. */
export function demoPassword() {
  if (process.env.DEMO_PASSWORD) return process.env.DEMO_PASSWORD;
  const file = process.env.ENV_FILE ?? resolve("..", ".env");
  const line = existsSync(file) ? readFileSync(file, "utf8").split(/\r?\n/).find((l) => l.startsWith("DEMO_PASSWORD=")) : undefined;
  if (!line) throw new Error("Falta DEMO_PASSWORD en .env o en el entorno");
  return line.slice(line.indexOf("=") + 1).replace(/^"|"$/g, "");
}

export async function login(page: Page, email: string) {
  await page.goto("/login");
  await page.getByLabel("Correo").fill(email);
  await page.getByLabel("Contraseña").fill(demoPassword());
  await page.getByRole("button", { name: "Iniciar sesión" }).click();
  await page.getByRole("link", { name: "Ver metas" }).waitFor();
}

/** Registra errores de consola, excepciones y respuestas 4xx/5xx durante la prueba. */
export function watch(page: Page) {
  const bad: string[] = [];
  page.on("pageerror", (e) => bad.push(`excepción: ${e.message}`));
  page.on("console", (m) => { if (m.type() === "error") bad.push(`consola: ${m.text()}`); });
  page.on("response", (r) => { if (r.status() >= 400) bad.push(`${r.status()} ${r.url()}`); });
  return bad;
}
