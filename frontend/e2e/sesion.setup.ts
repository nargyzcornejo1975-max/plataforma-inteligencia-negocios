import { test } from "@playwright/test";
import { login } from "./util";

test("inicia sesión como administración", async ({ page }) => {
  await login(page, "admin@demo.example");
  await page.context().storageState({ path: "e2e/.auth/admin.json" });
});
