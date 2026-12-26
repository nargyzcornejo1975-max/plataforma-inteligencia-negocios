import { readFileSync } from "node:fs";
import { expect, test } from "@playwright/test";
import { login, watch } from "./util";

const PAGES: [string, string][] = [
  ["/", "Centro de mando"], ["/metas", "Metas"], ["/alertas", "Alertas"], ["/ventas", "Ventas"], ["/pronostico", "Pronóstico de ventas"], ["/demanda", "Demanda"], ["/inventario", "Inventario"],
  ["/rentabilidad", "Rentabilidad"], ["/escenarios", "Escenarios"], ["/reportes", "Reportes"], ["/datos", "Datos"], ["/modelos", "Modelos"], ["/usuarios", "Usuarios"]];
const SHOTS = process.env.SHOTS_DIR;

for (const [path, title] of PAGES) test(`abre ${title} sin errores`, async ({ page }) => {
  const bad = watch(page);
  await page.goto(path);
  await expect(page.getByRole("heading", { level: 1 })).toContainText(path === "/" ? /(arriba|abajo|igual|lleva).*meta/ : title);
  await page.waitForLoadState("networkidle");
  await expect(page.locator("main [role=alert]")).toHaveCount(0);
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/${path.slice(1) || "inicio"}.png`, fullPage: true });
  expect(bad).toEqual([]);
});

test("una página protegida exige iniciar sesión", async ({ browser }) => {
  const page = await (await browser.newContext({ storageState: { cookies: [], origins: [] } })).newPage();
  await page.goto("/ventas");
  await expect(page).toHaveURL(/\/login/);
});

test("el filtro de sucursal cambia las cifras y queda en la dirección", async ({ page }) => {
  await page.goto("/ventas");
  const total = page.locator("main").getByText(/^\$[\d,]+/).first();
  await expect(total).toBeVisible();
  const before = await total.textContent();
  await page.getByRole("button", { name: "Sucursales" }).click();
  await page.getByLabel("Sucursal Centro").check();
  await page.getByLabel("Sucursal Norte").check();
  await expect(page).toHaveURL(/suc=\d+(,|%2C)\d+/);
  await page.getByLabel("Sucursal Norte").uncheck();
  await expect(page).toHaveURL(/suc=\d+(&|$)/);
  await expect(total).not.toHaveText(before!);
  await page.reload();
  await expect(page.getByRole("button", { name: "Sucursal Centro" })).toBeVisible();
});

test("la simulación compara con el pronóstico oficial", async ({ page }) => {
  await page.goto("/escenarios");
  const price = page.getByLabel(/Precio de venta/);
  await price.focus();
  for (let i = 0; i < 10; i++) await price.press("ArrowRight");
  await page.getByRole("button", { name: "Simular", exact: true }).click();
  await expect(page.getByRole("cell", { name: "Margen bruto" })).toBeVisible();
});

test("genera un reporte en Excel", async ({ page }) => {
  await page.goto("/reportes");
  await page.getByRole("button", { name: "Excel" }).click();
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Generar reporte" }).click()]);
  expect(file.suggestedFilename()).toMatch(/\.xlsx$/);
  expect(readFileSync(await file.path()).subarray(0, 2).toString()).toBe("PK");
});

test("muestra la información guardada y descarga la plantilla", async ({ page }) => {
  await page.goto("/datos");
  await expect(page.getByRole("cell", { name: "Ventas diarias", exact: true })).toBeVisible();
  const [file] = await Promise.all([page.waitForEvent("download"), page.getByRole("button", { name: "Descargar plantilla" }).click()]);
  expect(file.suggestedFilename()).toBe("plantilla_daily_sales.xlsx");
});

test("importa metas existentes sin duplicarlas y muestra los errores", async ({ page }) => {
  const [head, ...rows] = readFileSync(process.env.TARGETS_CSV ?? "../data/synthetic/CAFE-DEMO/sales_targets.csv", "utf8").trim().split(/\r?\n/);
  const last = rows.slice(-4), broken = last[0].split(",").map((_, i) => (i === 0 ? "NO-EXISTE" : last[0].split(",")[i])).join(",");
  await page.goto("/datos");
  await page.getByLabel("Contenido").selectOption("sales_targets");
  await page.locator("input[type=file]").setInputFiles({ name: "metas_prueba.csv", mimeType: "text/csv", buffer: Buffer.from([head, ...last, broken].join("\n")) });
  await page.getByRole("button", { name: "Validar" }).click();
  await expect(page.getByText("NO-EXISTE").last()).toBeVisible();
  await page.getByRole("button", { name: "Importar 4 registros" }).click();
  await expect(page.getByText(/0 registros nuevos, 4 actualizados y 1 rechazados/)).toBeVisible();
});

test("cambia al tema claro y lo conserva", async ({ page }) => {
  await page.goto("/");
  await page.getByRole("button", { name: "Claro" }).click();
  await page.reload();
  await expect(page.getByRole("button", { name: "Oscuro" })).toBeVisible();
  await page.waitForLoadState("networkidle");
  if (SHOTS) await page.screenshot({ path: `${SHOTS}/claro.png`, fullPage: true });
});

test("funciona en un teléfono sin desbordar la página", async ({ page }) => {
  await page.setViewportSize({ width: 390, height: 844 });
  for (const p of ["/", "/ventas", "/inventario", "/modelos"]) {
    await page.goto(p);
    await page.waitForLoadState("networkidle");
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), p).toBeLessThanOrEqual(0);
    if (SHOTS) await page.screenshot({ path: `${SHOTS}/movil_${p.slice(1) || "inicio"}.png` });
  }
  await page.getByRole("button", { name: "Abrir menú" }).click();
  await page.getByRole("link", { name: "Metas" }).click();
  await expect(page.getByRole("heading", { level: 1 })).toContainText("Metas");
});

test("la gerencia de sucursal solo ve la suya y no administra", async ({ browser }) => {
  const page = await (await browser.newContext({ storageState: { cookies: [], origins: [] } })).newPage();
  await login(page, "sur@demo.example");
  await expect(page.getByRole("link", { name: "Usuarios" })).toHaveCount(0);
  await page.getByRole("button", { name: "Sucursales" }).click();
  await expect(page.locator("header input[type=checkbox]")).toHaveCount(1);
  await page.goto("/usuarios");
  await expect(page.getByRole("heading", { name: "Sin acceso" })).toBeVisible();
});
