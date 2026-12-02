import { expect, test } from "@playwright/test";
import { loginAsTestAdmin } from "./authentication.js";

test("login errors, protected navigation, and logout work", async ({ page }) => {
  await page.route("**/api/assistant/chat", (route) =>
    route.fulfill({
      status: 200,
      contentType: "application/json",
      body: JSON.stringify({
        answer: "Mocked Playwright response",
        tools_used: [],
      }),
    })
  );

  await page.goto("/products");
  await expect(page).toHaveURL(/\/login$/);
  await expect(
    page.getByRole("heading", { name: "Welcome back" })
  ).toBeVisible();
  await expect(page.getByRole("textbox", { name: "Email" })).toBeVisible();
  await expect(page.getByLabel("Password")).toBeVisible();

  await page.getByLabel("Email").fill("missing-user@example.test");
  await page.getByLabel("Password").fill("incorrect-password");
  await page.getByRole("button", { name: "Sign in" }).click();
  await expect(page.getByRole("alert")).toHaveText("Invalid email or password.");

  await loginAsTestAdmin(page);

  await expect(page).toHaveURL("/");
  await expect(page.getByRole("heading", { name: "Dashboard" })).toBeVisible();
  await page.getByRole("link", { name: "Products", exact: true }).click();
  await expect(page).toHaveURL("/products");
  await expect(
    page.getByRole("link", { name: "Products", exact: true })
  ).toHaveAttribute("aria-current", "page");
  await expect(
    page.getByRole("heading", { name: "Products" }).first()
  ).toBeVisible();

  await page.getByRole("button", { name: "Sign out" }).click();
  await expect(page).toHaveURL("/login");
  await page.goto("/products");
  await expect(page).toHaveURL(/\/login$/);
  await expect(
    page.getByRole("heading", { name: "Welcome back" })
  ).toBeVisible();
});
