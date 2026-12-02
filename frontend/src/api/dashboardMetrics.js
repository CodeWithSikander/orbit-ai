export function dashboardMetricsFromResponses({
  products,
  inventory,
  customers,
  suppliers,
  salesOrders,
  purchaseOrders,
  lowStock,
}) {
  return {
    products: products.total,
    inventory: inventory.total,
    customers: customers.total,
    suppliers: suppliers.total,
    salesOrders: salesOrders.total,
    purchaseOrders: purchaseOrders.total,
    lowStock: lowStock.total,
  };
}
