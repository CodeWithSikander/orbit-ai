import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { loginAsTestAdmin } from "./authentication.js";

test("creates a product and manages its inventory through the UI", async ({
  page,
}) => {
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

  const suffix = randomUUID().replace(/-/g, "").toUpperCase();
  const productName = `Browser E2E Product ${suffix}`;
  const sku = `E2E-${suffix}`;

  await page.goto("/products");
  await expect(
    page.getByRole("heading", { name: "Welcome back" })
  ).toBeVisible();
  await loginAsTestAdmin(page);
  await page.getByRole("link", { name: "Products", exact: true }).click();
  await expect(
    page.getByRole("heading", { name: "Products" }).first()
  ).toBeVisible();
  await expect(page.getByRole("button", { name: "Add product" })).toBeVisible();

  await test.step("Create and inspect a product in the UI", async () => {
    await page.getByRole("button", { name: "Add product" }).click();
    const createDialog = page.getByRole("dialog", { name: "Create Product" });
    await createDialog.getByLabel("Product name").fill(productName);
    await createDialog.getByLabel("SKU").fill(sku);
    await createDialog
      .getByLabel("Description")
      .fill("Temporary product created by the Chromium E2E workflow.");
    await createDialog.getByLabel("Price").fill("19.95");
    await createDialog.getByLabel("Availability").selectOption("true");
    await createDialog.getByRole("button", { name: "Save" }).click();

    await expect(page.getByText("Product created.", { exact: true })).toBeVisible();
    const productRow = page.getByRole("row").filter({ hasText: productName });
    await expect(productRow).toBeVisible();
    await expect(productRow).toContainText(sku);
    await productRow.getByRole("button", { name: "View" }).click();

    const details = page.getByRole("dialog", { name: "Product details" });
    await expect(details.getByText(productName)).toBeVisible();
    await expect(details.getByText(sku)).toBeVisible();
    await expect(details.getByText("19.95")).toBeVisible();
    await details.getByRole("button", { name: "Close modal" }).click();
  });

  await test.step("Create inventory through the supported UI flow", async () => {
    await page.getByRole("link", { name: "Inventory" }).click();
    await expect(
      page.getByRole("heading", { name: "Inventory" }).first()
    ).toBeVisible();
    await expect(page.getByRole("heading", { name: "No inventory records" })).toBeVisible();

    await page.getByRole("button", { name: "Add inventory record" }).click();
    const inventoryDialog = page.getByRole("dialog", {
      name: "Create inventory record",
    });
    await inventoryDialog
      .getByRole("combobox", { name: "Product" })
      .selectOption({ label: `${productName} (${sku})` });
    await inventoryDialog.getByLabel("Starting quantity").fill("0");
    await inventoryDialog.getByLabel("Reorder level").fill("4");
    await inventoryDialog.getByLabel("Warehouse location").fill("E2E Shelf A1");
    await inventoryDialog
      .getByRole("button", { name: "Create record" })
      .click();

    await expect(
      page.getByText("Inventory record created.", { exact: true })
    ).toBeVisible();
    const inventoryRow = page.getByRole("row").filter({ hasText: productName });
    await expect(inventoryRow).toBeVisible();
    await expect(
      inventoryRow.getByRole("cell").nth(1).getByText("0", { exact: true })
    ).toBeVisible();
  });

  await test.step("Adjust stock and verify persistence after reload", async () => {
    const inventoryRow = page.getByRole("row").filter({ hasText: productName });
    await inventoryRow.getByRole("button", { name: "Manage stock" }).click();
    const manageDialog = page.getByRole("dialog", { name: "Manage inventory" });
    await expect(manageDialog.getByText(/Current quantity:\s*0/)).toBeVisible();
    await manageDialog
      .getByLabel("Adjustment direction")
      .selectOption("increase");
    await manageDialog.getByLabel("Adjustment quantity").fill("7");

    let confirmationMessage = "";
    page.once("dialog", async (dialog) => {
      confirmationMessage = dialog.message();
      await dialog.accept();
    });
    await manageDialog.getByRole("button", { name: "Adjust" }).click();

    await expect(
      manageDialog.getByText("Stock increased.", { exact: true })
    ).toBeVisible();
    expect(confirmationMessage).toBe("Adjust stock from 0 to 7?");
    await expect(inventoryRow.getByRole("cell").nth(1)).toHaveText("7");

    await page.reload();
    await expect(
      page.getByRole("heading", { name: "Inventory" }).first()
    ).toBeVisible();
    const persistedRow = page.getByRole("row").filter({ hasText: productName });
    await expect(persistedRow.getByRole("cell").nth(1)).toHaveText("7");
  });
});
