import apiClient, { extractApiError } from "./client.js";

export const authApi = {
  async login(credentials) {
    const { data } = await apiClient.post("/api/v1/auth/login", credentials);
    return data;
  },
  async register(payload) {
    const { data } = await apiClient.post("/api/v1/auth/register", payload);
    return data;
  },
  async me() {
    const { data } = await apiClient.get("/api/v1/auth/me");
    return data;
  },
};

export const assistantApi = {
  async chat({ message, context = [] }) {
    const { data } = await apiClient.post("/api/assistant/chat", {
      message,
      context,
    });
    if (
      !data ||
      typeof data.answer !== "string" ||
      !data.answer.trim() ||
      !Array.isArray(data.tools_used) ||
      !data.tools_used.every((tool) => typeof tool === "string")
    ) {
      const error = new Error("The assistant returned an invalid response.");
      error.code = "ASSISTANT_INVALID_RESPONSE";
      throw error;
    }
    return { answer: data.answer, tools_used: data.tools_used };
  },
};

function createResourceApi(basePath) {
  return {
    async list({ skip = 0, limit = 50, ...filters } = {}) {
      const params = { skip, limit };
      for (const [key, value] of Object.entries(filters)) {
        if (value !== undefined && value !== null && value !== "") {
          params[key] = value;
        }
      }
      const { data } = await apiClient.get(basePath, { params });
      return data;
    },
    async getById(id) {
      const { data } = await apiClient.get(`${basePath}/${id}`);
      return data;
    },
    async create(payload) {
      const { data } = await apiClient.post(basePath, payload);
      return data;
    },
    async update(id, payload) {
      const { data } = await apiClient.patch(`${basePath}/${id}`, payload);
      return data;
    },
    async remove(id) {
      await apiClient.delete(`${basePath}/${id}`);
    },
  };
}

export const productsApi = createResourceApi("/api/v1/products");
export const customersApi = createResourceApi("/api/v1/customers");
export const suppliersApi = createResourceApi("/api/v1/suppliers");
export const employeesApi = createResourceApi("/api/v1/employees");

export const inventoryApi = {
  ...createResourceApi("/api/v1/inventory"),
  async listLowStock({ skip = 0, limit = 20, search } = {}) {
    const { data } = await apiClient.get("/api/v1/inventory/low-stock", {
      params: { skip, limit, ...(search ? { search } : {}) },
    });
    return data;
  },
  async getByProductId(productId) {
    const { data } = await apiClient.get(
      `/api/v1/inventory/by-product/${productId}`
    );
    return data;
  },
  async adjustStock(productId, payload) {
    const { data } = await apiClient.post(
      `/api/v1/inventory/by-product/${productId}/adjust`,
      payload
    );
    return data;
  },
};

function createOrderApi(basePath) {
  return {
    ...createResourceApi(basePath),
    async getDetails(id) {
      const { data } = await apiClient.get(`${basePath}/${id}/details`);
      return data;
    },
  };
}

export const salesOrdersApi = createOrderApi("/api/v1/sales-orders");
export const salesOrderItemsApi = createResourceApi("/api/v1/sales-order-items");
export const purchaseOrdersApi = createOrderApi("/api/v1/purchase-orders");
export const purchaseOrderItemsApi = createResourceApi(
  "/api/v1/purchase-order-items"
);

export const reportsApi = {
  async inventorySummary() {
    const { data } = await apiClient.get("/api/v1/reports/inventory-summary");
    return data;
  },
  async salesSummary(params = {}) {
    const { data } = await apiClient.get("/api/v1/reports/sales", { params });
    return data;
  },
  async purchaseSummary(params = {}) {
    const { data } = await apiClient.get("/api/v1/reports/purchases", { params });
    return data;
  },
  async topSellingProducts(params = {}) {
    const { data } = await apiClient.get(
      "/api/v1/reports/top-selling-products",
      { params }
    );
    return data;
  },
  async recentSalesOrders(params = {}) {
    const { data } = await apiClient.get(
      "/api/v1/reports/recent-sales-orders",
      { params }
    );
    return data;
  },
  async recentPurchaseOrders(params = {}) {
    const { data } = await apiClient.get(
      "/api/v1/reports/recent-purchase-orders",
      { params }
    );
    return data;
  },
};

const csvExportNames = new Set([
  "products",
  "inventory",
  "customers",
  "suppliers",
  "sales-orders",
  "purchase-orders",
]);

export const exportsApi = {
  async download(resource, params = {}) {
    if (!csvExportNames.has(resource)) {
      throw new Error("Unsupported CSV export.");
    }
    try {
      const response = await apiClient.get(
        `/api/v1/exports/${resource}.csv`,
        { params, responseType: "blob" }
      );
      const disposition = response.headers["content-disposition"] || "";
      const filename =
        /filename="?([^";]+)"?/i.exec(disposition)?.[1] || `${resource}.csv`;
      return { blob: response.data, filename };
    } catch (error) {
      const body = error.response?.data;
      if (body && typeof body.text === "function") {
        const text = await body.text();
        if (text) {
          let payload;
          try {
            payload = JSON.parse(text);
          } catch {
            payload = null;
          }
          if (payload !== null) {
            const message = extractApiError({ response: { data: payload } });
            if (message !== "Request failed.") {
              throw new Error(message);
            }
          }
        }
      }
      throw error;
    }
  },
};
