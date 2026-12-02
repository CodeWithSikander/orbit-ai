import { randomUUID } from "node:crypto";
import { expect, test } from "@playwright/test";
import { loginAsTestAdmin } from "./authentication.js";

test("creates a sales order, verifies its total, and ships it once", async ({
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
  const customerName = `Browser E2E Customer ${suffix}`;
  const customerEmail = `sales-${suffix.toLowerCase()}@example.test`;
  const productName = `Browser E2E Sales Product ${suffix}`;
  const sku = `SALES-${suffix}`;
  const orderNumber = `SO-E2E-${suffix}`;
  const unitPrice = "12.50";
  const quantity = 4;
  const expectedTotal = "$50.00";

  await page.goto("/customers");
  await expect(
    page.getByRole("heading", { name: "Welcome back" })
  ).toBeVisible();
  await loginAsTestAdmin(page);

  await test.step("Create a customer through the UI", async () => {
    await page.getByRole("link", { name: "Customers", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "Customers" }).first()
    ).toBeVisible();
    await page.getByRole("button", { name: "Add customer" }).click();

    const customerDialog = page.getByRole("dialog", {
      name: "Create Customer",
    });
    await customerDialog.getByLabel("Full name").fill(customerName);
    await customerDialog.getByLabel("Email").fill(customerEmail);
    await customerDialog.getByRole("button", { name: "Save" }).click();

    await expect(
      page.getByText("Customer created.", { exact: true })
    ).toBeVisible();
    await expect(
      page.getByRole("row").filter({ hasText: customerName })
    ).toBeVisible();
  });

  await test.step("Create a product and starting inventory through the UI", async () => {
    await page.getByRole("link", { name: "Products", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "Products" }).first()
    ).toBeVisible();
    await page.getByRole("button", { name: "Add product" }).click();

    const productDialog = page.getByRole("dialog", { name: "Create Product" });
    await productDialog.getByLabel("Product name").fill(productName);
    await productDialog.getByLabel("SKU").fill(sku);
    await productDialog.getByLabel("Description").fill(
      "Temporary product for the sales browser workflow."
    );
    await productDialog.getByLabel("Price").fill(unitPrice);
    await productDialog.getByLabel("Availability").selectOption("true");
    await productDialog.getByRole("button", { name: "Save" }).click();

    await expect(
      page.getByText("Product created.", { exact: true })
    ).toBeVisible();
    await expect(
      page.getByRole("row").filter({ hasText: productName })
    ).toBeVisible();

    await page.getByRole("link", { name: "Inventory", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "Inventory" }).first()
    ).toBeVisible();
    await page.getByRole("button", { name: "Add inventory record" }).click();

    const inventoryDialog = page.getByRole("dialog", {
      name: "Create inventory record",
    });
    await inventoryDialog
      .getByRole("combobox", { name: "Product" })
      .selectOption({ label: `${productName} (${sku})` });
    await inventoryDialog.getByLabel("Starting quantity").fill("10");
    await inventoryDialog.getByLabel("Reorder level").fill("2");
    await inventoryDialog
      .getByLabel("Warehouse location")
      .fill("E2E Sales Shelf");
    await inventoryDialog
      .getByRole("button", { name: "Create record" })
      .click();

    await expect(
      page.getByText("Inventory record created.", { exact: true })
    ).toBeVisible();
    const inventoryRow = page.getByRole("row").filter({ hasText: productName });
    await expect(inventoryRow.getByRole("cell").nth(1)).toHaveText("10");
  });

  await test.step("Create the sales order and verify backend totals", async () => {
    await page.getByRole("link", { name: "Sales Orders", exact: true }).click();
    await expect(
      page.getByRole("heading", { name: "Sales Orders" }).first()
    ).toBeVisible();
    await expect(page.getByRole("heading", { name: "No orders yet" })).toBeVisible();

    await page.getByRole("button", { name: "Create order", exact: true }).click();
    const createOrderDialog = page.getByRole("dialog", {
      name: "Create Sales Order",
    });
    await createOrderDialog
      .getByRole("combobox", { name: "Customer" })
      .selectOption({ label: customerName });
    await createOrderDialog.getByLabel("Order number").fill(orderNumber);
    await createOrderDialog
      .getByRole("button", { name: "Create order" })
      .click();

    await expect(
      page.getByText("Sales Order created in pending status.", { exact: true })
    ).toBeVisible();
    const orderRow = page.getByRole("row").filter({ hasText: orderNumber });
    await expect(orderRow).toBeVisible();
    await expect(orderRow.getByRole("cell").nth(1)).toHaveText(customerName);
    await expect(orderRow.getByRole("cell").nth(2)).toHaveText("pending");
    await expect(orderRow.getByRole("cell").nth(3)).toHaveText("$0.00");
    await orderRow.getByRole("button", { name: "View" }).click();

    const orderDetails = page.getByRole("dialog", { name: orderNumber });
    await expect(orderDetails.getByText(customerName, { exact: true })).toBeVisible();
    await expect(orderDetails.getByLabel("Update status")).toHaveValue("pending");
    await expect(
      orderDetails
        .getByText("Total (from backend)")
        .locator("..")
        .getByText("$0.00", { exact: true })
    ).toBeVisible();

    await orderDetails
      .getByRole("combobox", { name: "Product" })
      .selectOption({ label: `${productName} (${sku})` });
    await orderDetails.getByLabel("Quantity").fill(String(quantity));
    await expect(orderDetails.getByLabel("Unit price")).toHaveValue(unitPrice);
    await orderDetails.getByRole("button", { name: "Add item" }).click();

    await expect(
      orderDetails.getByText(
        "Order item added. The backend recalculated the order total.",
        { exact: true }
      )
    ).toBeVisible();
    const itemRow = orderDetails
      .getByRole("row")
      .filter({ hasText: productName });
    await expect(itemRow.getByRole("cell").nth(1)).toHaveText(String(quantity));
    await expect(itemRow.getByRole("cell").nth(2)).toHaveText("$12.50");
    await expect(itemRow.getByRole("cell").nth(3)).toHaveText(expectedTotal);
    await expect(
      orderDetails
        .getByText("Total (from backend)")
        .locator("..")
        .getByText(expectedTotal, { exact: true })
    ).toBeVisible();
    await expect(orderRow.getByRole("cell").nth(3)).toHaveText(expectedTotal);
  });

  await test.step("Verify pending orders do not reserve or deduct stock", async () => {
    await page.getByRole("dialog", { name: orderNumber })
      .getByRole("button", { name: "Close modal" })
      .click();
    await page.getByRole("link", { name: "Inventory", exact: true }).click();
    await page.getByRole("searchbox", { name: "Search inventory" }).fill(sku);
    await page.getByRole("button", { name: "Search", exact: true }).click();

    const inventoryRow = page.getByRole("row").filter({ hasText: productName });
    await expect(inventoryRow.getByRole("cell").nth(1)).toHaveText("10");
  });

  await test.step("Ship once and verify stock deduction", async () => {
    await page.getByRole("link", { name: "Sales Orders", exact: true }).click();
    const orderRow = page.getByRole("row").filter({ hasText: orderNumber });
    await orderRow.getByRole("button", { name: "View" }).click();
    const orderDetails = page.getByRole("dialog", { name: orderNumber });
    await orderDetails.getByLabel("Update status").selectOption("shipped");

    let confirmationMessage = "";
    page.once("dialog", async (dialog) => {
      confirmationMessage = dialog.message();
      await dialog.accept();
    });
    await orderDetails.getByRole("button", { name: "Save status" }).click();

    await expect(
      orderDetails.getByText("Order status updated.", { exact: true })
    ).toBeVisible();
    expect(confirmationMessage).toBe(
      "Shipping this order will reduce inventory. Continue?"
    );
    await expect(orderDetails.getByText("shipped", { exact: true })).toBeVisible();
    await orderDetails.getByRole("button", { name: "Close modal" }).click();
    await expect(orderRow.getByRole("cell").nth(2)).toHaveText("shipped");
    await expect(orderRow.getByRole("cell").nth(3)).toHaveText(expectedTotal);

    await page.getByRole("link", { name: "Inventory", exact: true }).click();
    await page.getByRole("searchbox", { name: "Search inventory" }).fill(sku);
    await page.getByRole("button", { name: "Search", exact: true }).click();
    const updatedInventoryRow = page
      .getByRole("row")
      .filter({ hasText: productName });
    await expect(updatedInventoryRow.getByRole("cell").nth(1)).toHaveText("6");
  });
});
