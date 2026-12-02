import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

const storedValues = new Map();
globalThis.sessionStorage = {
  getItem(key) {
    return storedValues.get(key) ?? null;
  },
  setItem(key, value) {
    storedValues.set(key, String(value));
  },
  removeItem(key) {
    storedValues.delete(key);
  },
};

const unauthorizedEvents = [];
globalThis.window = {
  dispatchEvent(event) {
    unauthorizedEvents.push(event.type);
    return true;
  },
};

const { default: apiClient, extractApiError, getStoredToken, setStoredToken } =
  await import("../src/api/client.js");
const { dashboardMetricsFromResponses } = await import(
  "../src/api/dashboardMetrics.js"
);
const {
  buildListQuery,
  fetchListPage,
  getListState,
  getPaginationState,
} = await import("../src/api/listing.js");
const {
  assistantApi,
  customersApi,
  exportsApi,
  inventoryApi,
  purchaseOrdersApi,
  productsApi,
  purchaseOrderItemsApi,
  reportsApi,
  salesOrdersApi,
  suppliersApi,
} = await import("../src/api/services.js");
const originalAdapter = apiClient.defaults.adapter;

afterEach(() => {
  apiClient.defaults.adapter = originalAdapter;
  setStoredToken(null);
  unauthorizedEvents.length = 0;
});

test("attaches the stored access token to API requests", async () => {
  setStoredToken("test-access-token");
  let authorization;
  apiClient.defaults.adapter = async (config) => {
    authorization = config.headers.get("Authorization");
    return {
      config,
      data: { ok: true },
      headers: {},
      status: 200,
      statusText: "OK",
    };
  };

  const response = await apiClient.get("/api/v1/products");

  assert.equal(response.data.ok, true);
  assert.equal(authorization, "Bearer test-access-token");
});

test("clears an expired token once without treating login 401 as session expiry", async () => {
  apiClient.defaults.adapter = async (config) => {
    throw {
      config,
      response: { status: 401, data: { detail: "Invalid credentials" } },
    };
  };

  setStoredToken("expired-token");
  await assert.rejects(apiClient.get("/api/v1/products"));
  assert.equal(getStoredToken(), null);
  assert.deepEqual(unauthorizedEvents, ["orbit-auth-unauthorized"]);

  setStoredToken("existing-token");
  await assert.rejects(apiClient.post("/api/v1/auth/login", {}));
  assert.equal(getStoredToken(), "existing-token");
  assert.deepEqual(unauthorizedEvents, ["orbit-auth-unauthorized"]);
});

test("formats backend validation details for the UI", () => {
  const message = extractApiError({
    response: {
      data: {
        detail: [
          { loc: ["body", "price"], msg: "Input should be greater than or equal to 0" },
          { loc: ["body", "sku"], msg: "Field required" },
        ],
      },
    },
  });

  assert.equal(
    message,
    "price: Input should be greater than or equal to 0; sku: Field required"
  );
});

test("dashboard counts use backend pagination totals, not the current page length", () => {
  const response = {
    items: [{ id: 1 }],
    total: 37,
    skip: 0,
    limit: 1,
  };
  const metrics = dashboardMetricsFromResponses({
    products: response,
    inventory: response,
    customers: response,
    suppliers: response,
    salesOrders: response,
    purchaseOrders: response,
    lowStock: response,
  });

  assert.equal(metrics.products, 37);
  assert.equal(metrics.lowStock, 37);
  assert.equal("revenue" in metrics, false);
});

test("business services use the backend paths, methods, and pagination parameters", async () => {
  const requests = [];
  apiClient.defaults.adapter = async (config) => {
    requests.push(config);
    return {
      config,
      data: { items: [], total: 0, skip: 0, limit: 10 },
      headers: {},
      status: 200,
      statusText: "OK",
    };
  };

  await productsApi.list({ skip: 20, limit: 10 });
  await inventoryApi.listLowStock({ skip: 10, limit: 10 });
  await inventoryApi.adjustStock(5, { direction: "decrease", quantity: 2 });
  await salesOrdersApi.getDetails(11);
  await purchaseOrderItemsApi.create({
    purchase_order_id: 7,
    product_id: 5,
    quantity: 2,
    unit_cost: 3.25,
  });

  assert.deepEqual(
    requests.map(({ method, url }) => [method, url]),
    [
      ["get", "/api/v1/products"],
      ["get", "/api/v1/inventory/low-stock"],
      ["post", "/api/v1/inventory/by-product/5/adjust"],
      ["get", "/api/v1/sales-orders/11/details"],
      ["post", "/api/v1/purchase-order-items"],
    ]
  );
  assert.deepEqual(requests[0].params, { skip: 20, limit: 10 });
  assert.deepEqual(requests[1].params, { skip: 10, limit: 10 });
  assert.deepEqual(JSON.parse(requests[2].data), {
    direction: "decrease",
    quantity: 2,
  });
  assert.deepEqual(JSON.parse(requests[4].data), {
    purchase_order_id: 7,
    product_id: 5,
    quantity: 2,
    unit_cost: 3.25,
  });
});

test("inventory creation and editing use existing API methods and display validation details", async () => {
  const requests = [];
  apiClient.defaults.adapter = async (config) => {
    requests.push(config);
    if (config.method === "post") {
      throw {
        config,
        response: {
          status: 422,
          data: {
            detail: [
              {
                loc: ["body", "product_id"],
                msg: "Inventory for this product already exists.",
              },
            ],
          },
        },
      };
    }
    return {
      config,
      data: { id: 8, product_id: 4, quantity: 0, reorder_level: 5 },
      headers: {},
      status: 200,
      statusText: "OK",
    };
  };

  await assert.rejects(
    inventoryApi.create({
      product_id: 4,
      quantity: 0,
      reorder_level: 5,
      warehouse_location: "A-1",
    }),
    (error) => {
      assert.equal(
        extractApiError(error),
        "product_id: Inventory for this product already exists."
      );
      return true;
    }
  );
  const updated = await inventoryApi.update(8, {
    reorder_level: 5,
    warehouse_location: "A-1",
  });

  assert.equal(updated.id, 8);
  assert.deepEqual(
    requests.map(({ method, url }) => [method, url]),
    [
      ["post", "/api/v1/inventory"],
      ["patch", "/api/v1/inventory/8"],
    ]
  );
  assert.deepEqual(JSON.parse(requests[0].data), {
    product_id: 4,
    quantity: 0,
    reorder_level: 5,
    warehouse_location: "A-1",
  });
  assert.deepEqual(JSON.parse(requests[1].data), {
    reorder_level: 5,
    warehouse_location: "A-1",
  });
});

test("business list APIs pass search and filter parameters without changing pagination", async () => {
  const requests = [];
  apiClient.defaults.adapter = async (config) => {
    requests.push(config);
    return {
      config,
      data: { items: [], total: 0, skip: 0, limit: 10 },
      headers: {},
      status: 200,
      statusText: "OK",
    };
  };

  await productsApi.list({
    skip: 10,
    limit: 10,
    search: "widget",
    is_active: true,
  });
  await customersApi.list({
    skip: 0,
    limit: 10,
    search: "Ada",
    is_active: false,
  });
  await suppliersApi.list({ search: "Northwind" });
  await inventoryApi.list({ search: "widget", stock: "out-of-stock" });
  await salesOrdersApi.list({ search: "SO-10", status: "pending" });
  await purchaseOrdersApi.list({ search: "supplier", status: "received" });

  assert.deepEqual(
    requests.map(({ params }) => params),
    [
      { skip: 10, limit: 10, search: "widget", is_active: true },
      { skip: 0, limit: 10, search: "Ada", is_active: false },
      { skip: 0, limit: 50, search: "Northwind" },
      { skip: 0, limit: 50, search: "widget", stock: "out-of-stock" },
      { skip: 0, limit: 50, search: "SO-10", status: "pending" },
      { skip: 0, limit: 50, search: "supplier", status: "received" },
    ]
  );
});

test("list query building trims explicit searches and preserves boolean filters", () => {
  assert.deepEqual(
    buildListQuery({
      skip: 10,
      limit: 10,
      search: "  customer  ",
      filters: { is_active: false, status: "" },
    }),
    { skip: 10, limit: 10, search: "customer", is_active: false }
  );
  assert.deepEqual(
    buildListQuery({ skip: 0, limit: 10, search: "   " }),
    { skip: 0, limit: 10 }
  );
});

test("pagination state reports correct boundaries for first, last, and empty pages", () => {
  assert.deepEqual(getPaginationState({ skip: 0, total: 21, limit: 10 }), {
    pageNumber: 1,
    pageCount: 3,
    firstItem: 1,
    lastItem: 10,
    hasPrevious: false,
    hasNext: true,
  });
  assert.deepEqual(getPaginationState({ skip: 20, total: 21, limit: 10 }), {
    pageNumber: 3,
    pageCount: 3,
    firstItem: 21,
    lastItem: 21,
    hasPrevious: true,
    hasNext: false,
  });
  assert.deepEqual(getPaginationState({ skip: 0, total: 0, limit: 10 }), {
    pageNumber: 1,
    pageCount: 1,
    firstItem: 0,
    lastItem: 0,
    hasPrevious: false,
    hasNext: false,
  });
});

test("list state distinguishes loading, empty, failed, and stale-data views", () => {
  assert.equal(getListState({ loading: true, error: "", items: [] }), "loading");
  assert.equal(getListState({ loading: false, error: "", items: [] }), "empty");
  assert.equal(getListState({ loading: false, error: "failed", items: [] }), "error");
  assert.equal(
    getListState({ loading: false, error: "refresh failed", items: [{ id: 1 }] }),
    "ready"
  );
});

test("selector page loading requests the requested search and offset", async () => {
  let request;
  const expected = { items: [{ id: 24 }], total: 1, skip: 10, limit: 10 };
  const response = await fetchListPage(
    {
      async list(params) {
        request = params;
        return expected;
      },
    },
    { skip: 10, limit: 10, search: "Customer 24" }
  );

  assert.deepEqual(request, { skip: 10, limit: 10, search: "Customer 24" });
  assert.equal(response, expected);
});

test("assistant API posts bounded conversation data and parses the backend response", async () => {
  setStoredToken("assistant-access-token");
  let requestConfig;
  apiClient.defaults.adapter = async (config) => {
    requestConfig = config;
    return {
      config,
      data: {
        answer: "Two products are low on stock.",
        tools_used: ["get_inventory_summary"],
      },
      headers: {},
      status: 200,
      statusText: "OK",
    };
  };

  const request = {
    message: "What is low on stock?",
    context: [{ role: "user", content: "Check inventory." }],
  };
  const response = await assistantApi.chat(request);

  assert.equal(requestConfig.method, "post");
  assert.equal(requestConfig.url, "/api/assistant/chat");
  assert.equal(
    requestConfig.headers.get("Authorization"),
    "Bearer assistant-access-token"
  );
  assert.deepEqual(JSON.parse(requestConfig.data), request);
  assert.deepEqual(response, {
    answer: "Two products are low on stock.",
    tools_used: ["get_inventory_summary"],
  });
});

test("assistant API rejects malformed backend responses", async () => {
  apiClient.defaults.adapter = async (config) => ({
    config,
    data: { answer: "A response without the required tools_used field." },
    headers: {},
    status: 200,
    statusText: "OK",
  });

  await assert.rejects(
    assistantApi.chat({ message: "Question", context: [] }),
    { code: "ASSISTANT_INVALID_RESPONSE" }
  );
});

test("reports API passes date filters and limits to read-only report endpoints", async () => {
  const requests = [];
  apiClient.defaults.adapter = async (config) => {
    requests.push(config);
    return {
      config,
      data: [],
      headers: {},
      status: 200,
      statusText: "OK",
    };
  };

  await reportsApi.salesSummary({
    date_from: "2025-01-01",
    date_to: "2025-01-31",
  });
  await reportsApi.topSellingProducts({ date_from: "2025-01-01", limit: 5 });

  assert.deepEqual(
    requests.map(({ url, params }) => [url, params]),
    [
      [
        "/api/v1/reports/sales",
        { date_from: "2025-01-01", date_to: "2025-01-31" },
      ],
      [
        "/api/v1/reports/top-selling-products",
        { date_from: "2025-01-01", limit: 5 },
      ],
    ]
  );
});

test("CSV export requests a blob and reads the server download filename", async () => {
  const downloadBlob = new Blob(["ID,Name\r\n1,Widget\r\n"], {
    type: "text/csv",
  });
  let request;
  apiClient.defaults.adapter = async (config) => {
    request = config;
    return {
      config,
      data: downloadBlob,
      headers: { "content-disposition": 'attachment; filename="products.csv"' },
      status: 200,
      statusText: "OK",
    };
  };

  const result = await exportsApi.download("products", { search: "Widget" });

  assert.equal(request.url, "/api/v1/exports/products.csv");
  assert.equal(request.responseType, "blob");
  assert.deepEqual(request.params, { search: "Widget" });
  assert.equal(result.blob, downloadBlob);
  assert.equal(result.filename, "products.csv");
});

test("CSV export reports JSON API errors and preserves malformed response errors", async () => {
  const apiFailure = new Error("Request failed");
  apiFailure.response = {
    data: new Blob([JSON.stringify({ detail: "Invalid date range." })]),
  };
  apiClient.defaults.adapter = async () => {
    throw apiFailure;
  };

  await assert.rejects(exportsApi.download("sales-orders"), {
    message: "Invalid date range.",
  });

  const malformedFailure = new Error("Request failed");
  malformedFailure.response = { data: new Blob(["not-json"]) };
  apiClient.defaults.adapter = async () => {
    throw malformedFailure;
  };

  await assert.rejects(
    exportsApi.download("sales-orders"),
    (error) => error === malformedFailure
  );
});
