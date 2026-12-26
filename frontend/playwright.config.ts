import { defineConfig } from "@playwright/test";

// Requiere la API y la web en marcha con los datos de demostración. Usa Edge o Chrome instalados: no descarga navegadores.
export default defineConfig({
  testDir: "./e2e",
  timeout: 60_000,
  expect: { timeout: 25_000 },
  workers: 1,
  reporter: [["list"]],
  use: { baseURL: process.env.WEB_URL ?? "http://localhost:3100", channel: process.env.E2E_BROWSER ?? "msedge", viewport: { width: 1440, height: 900 }, locale: "es-MX", screenshot: "only-on-failure" },
  projects: [
    { name: "sesion", testMatch: /sesion\.setup\.ts/ },
    { name: "app", testMatch: /.*\.spec\.ts/, dependencies: ["sesion"], use: { storageState: "e2e/.auth/admin.json" } },
  ],
});
