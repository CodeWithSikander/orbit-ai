import { useCallback, useEffect, useState } from "react";
import {
  ArrowUpRight,
  Boxes,
  Building2,
  ClipboardList,
  Package,
  RefreshCw,
  ShoppingCart,
  Truck,
  Users,
} from "lucide-react";
import { Link } from "react-router-dom";
import { extractApiError } from "../api/client";
import { dashboardMetricsFromResponses } from "../api/dashboardMetrics";
import {
  customersApi,
  inventoryApi,
  productsApi,
  purchaseOrdersApi,
  salesOrdersApi,
  suppliersApi,
} from "../api/services";
import ErrorAlert from "../components/ErrorAlert";
import LoadingState from "../components/LoadingState";
import StatCard from "../components/StatCard";
import { useAuth } from "../contexts/AuthContext";

const cards = [
  { key: "products", title: "Products", icon: Package, accent: "indigo", to: "/products" },
  { key: "inventory", title: "Inventory records", icon: Boxes, accent: "sky", to: "/inventory" },
  { key: "customers", title: "Customers", icon: Users, accent: "emerald", to: "/customers" },
  { key: "suppliers", title: "Suppliers", icon: Building2, accent: "violet", to: "/suppliers" },
  { key: "salesOrders", title: "Sales orders", icon: ShoppingCart, accent: "amber", to: "/sales-orders" },
  {
    key: "purchaseOrders",
    title: "Purchase orders",
    icon: Truck,
    accent: "rose",
    to: "/purchase-orders",
  },
];

export default function DashboardPage() {
  const { user } = useAuth();
  const [summary, setSummary] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(true);

  const loadSummary = useCallback(async () => {
    setLoading(true);
    setError("");
    setSummary(null);
    try {
      const [
        products,
        inventory,
        customers,
        suppliers,
        salesOrders,
        purchaseOrders,
        lowStock,
      ] = await Promise.all([
        productsApi.list({ skip: 0, limit: 1 }),
        inventoryApi.list({ skip: 0, limit: 1 }),
        customersApi.list({ skip: 0, limit: 1 }),
        suppliersApi.list({ skip: 0, limit: 1 }),
        salesOrdersApi.list({ skip: 0, limit: 1 }),
        purchaseOrdersApi.list({ skip: 0, limit: 1 }),
        inventoryApi.listLowStock({ skip: 0, limit: 1 }),
      ]);
      setSummary(
        dashboardMetricsFromResponses({
          products,
          inventory,
          customers,
          suppliers,
          salesOrders,
          purchaseOrders,
          lowStock,
        })
      );
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadSummary();
  }, [loadSummary]);

  return (
    <section className="space-y-7">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-indigo-700">Overview</p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950">
            Good to see you, {user?.full_name?.split(" ")[0] || "there"}
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Your business records and operations at a glance.
          </p>
        </div>
        <div className="flex flex-wrap gap-2 self-start sm:self-auto">
          <button
            type="button"
            onClick={loadSummary}
            disabled={loading}
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
            Refresh
          </button>
          <Link
            to="/inventory"
            className="inline-flex items-center gap-2 rounded-xl border border-slate-200 bg-white px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
          >
            Review inventory <ArrowUpRight className="h-4 w-4" />
          </Link>
        </div>
      </div>

      <ErrorAlert message={error} onRetry={loadSummary} />
      {loading ? (
        <LoadingState message="Loading your business overview..." />
      ) : summary ? (
        <>
          <div className="grid gap-4 sm:grid-cols-2 xl:grid-cols-3">
            {cards.map(({ key, ...card }) => (
              <Link key={key} to={card.to} className="block">
                <StatCard
                  {...card}
                  value={summary[key]}
                  subtitle="Current total"
                />
              </Link>
            ))}
          </div>
          <Link
            to="/inventory?view=low-stock"
            className="flex flex-col justify-between gap-3 rounded-2xl border border-amber-200 bg-amber-50 p-5 sm:flex-row sm:items-center"
          >
            <div className="flex items-center gap-3">
              <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-white text-amber-700">
                <ClipboardList className="h-5 w-5" />
              </div>
              <div>
                <p className="font-semibold text-amber-950">Low-stock items</p>
                <p className="text-sm text-amber-800">
                  Inventory at or below its configured reorder level.
                </p>
              </div>
            </div>
            <span className="text-2xl font-bold text-amber-950">
              {summary.lowStock}
            </span>
          </Link>
        </>
      ) : null}
    </section>
  );
}
