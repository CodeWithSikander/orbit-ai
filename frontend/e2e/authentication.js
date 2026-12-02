import { expect } from "@playwright/test";

export async function loginAsTestAdmin(page) {
  await page.getByLabel("Email").fill(process.env.ORBIT_E2E_ADMIN_EMAIL);
  await page
    .getByLabel("Password")
    .fill(process.env.ORBIT_E2E_ADMIN_PASSWORD);
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
}
