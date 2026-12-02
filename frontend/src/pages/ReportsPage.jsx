import { useCallback, useEffect, useState } from "react";
import { Download, FileBarChart } from "lucide-react";
import { extractApiError } from "../api/client";
import { exportsApi, reportsApi } from "../api/services";
import {
  buildReportDateParams,
  getReportsViewState,
  triggerCsvDownload,
} from "../api/reportUtils";
import ErrorAlert from "../components/ErrorAlert";
import LoadingState from "../components/LoadingState";

const exports = [
  { resource: "products", label: "Products" },
  { resource: "inventory", label: "Inventory" },
  { resource: "customers", label: "Customers" },
  { resource: "suppliers", label: "Suppliers" },
  { resource: "sales-orders", label: "Sales orders" },
  { resource: "purchase-orders", label: "Purchase orders" },
];

function formatMoney(value) {
  return new Intl.NumberFormat(undefined, {
    style: "currency",
    currency: "USD",
  }).format(Number(value || 0));
}

function formatDate(value) {
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? "—" : date.toLocaleDateString();
}

function SummaryCard({ label, value, detail }) {
  return (
    <div className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
      <p className="text-sm font-medium text-slate-500">{label}</p>
      <p className="mt-2 text-2xl font-bold tracking-tight text-slate-950">
        {value}
      </p>
      {detail && <p className="mt-1 text-xs text-slate-500">{detail}</p>}
    </div>
  );
}

function StatusBreakdown({ counts }) {
  return (
    <dl className="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
      {Object.entries(counts).map(([status, count]) => (
        <div key={status} className="rounded-xl bg-slate-50 px-3 py-2.5">
          <dt className="text-xs capitalize text-slate-500">{status}</dt>
          <dd className="mt-1 font-semibold text-slate-900">{count}</dd>
        </div>
      ))}
    </dl>
  );
}

function RecentOrders({ title, rows }) {
  return (
    <section className="rounded-2xl border border-slate-200 bg-white shadow-xs">
      <div className="border-b border-slate-100 px-5 py-4">
        <h3 className="font-semibold text-slate-900">{title}</h3>
      </div>
      {rows.length === 0 ? (
        <p className="px-5 py-8 text-center text-sm text-slate-500">
          No orders found for this date range.
        </p>
      ) : (
        <div className="overflow-x-auto">
          <table className="w-full min-w-[560px] text-left text-sm">
            <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
              <tr>
                <th className="px-5 py-3 font-semibold">Order</th>
                <th className="px-5 py-3 font-semibold">Account</th>
                <th className="px-5 py-3 font-semibold">Status</th>
                <th className="px-5 py-3 font-semibold">Total</th>
                <th className="px-5 py-3 font-semibold">Date</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {rows.map((order) => (
                <tr key={order.order_id}>
                  <td className="px-5 py-3 font-medium text-slate-900">
                    {order.order_number}
                  </td>
                  <td className="px-5 py-3 text-slate-700">{order.party_name}</td>
                  <td className="px-5 py-3 capitalize text-slate-700">
                    {order.status}
                  </td>
                  <td className="px-5 py-3 text-slate-800">
                    {formatMoney(order.total_amount)}
                  </td>
                  <td className="px-5 py-3 text-slate-600">
                    {formatDate(order.order_date)}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </section>
  );
}

export default function ReportsPage() {
  const [dateFrom, setDateFrom] = useState("");
  const [dateTo, setDateTo] = useState("");
  const [appliedDates, setAppliedDates] = useState({});
  const [reports, setReports] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [exportError, setExportError] = useState("");
  const [notice, setNotice] = useState("");
  const [exporting, setExporting] = useState("");

  const loadReports = useCallback(async () => {
    setLoading(true);
    setError("");
    setReports(null);
    try {
      const [
        inventory,
        sales,
        purchases,
        topProducts,
        recentSales,
        recentPurchases,
      ] = await Promise.all([
        reportsApi.inventorySummary(),
        reportsApi.salesSummary(appliedDates),
        reportsApi.purchaseSummary(appliedDates),
        reportsApi.topSellingProducts({ ...appliedDates, limit: 10 }),
        reportsApi.recentSalesOrders({ ...appliedDates, limit: 10 }),
        reportsApi.recentPurchaseOrders({ ...appliedDates, limit: 10 }),
      ]);
      setReports({
        inventory,
        sales,
        purchases,
        topProducts,
        recentSales,
        recentPurchases,
      });
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setLoading(false);
    }
  }, [appliedDates]);

  useEffect(() => {
    loadReports();
  }, [loadReports]);

  const applyDateRange = (event) => {
    event.preventDefault();
    try {
      setAppliedDates(buildReportDateParams(dateFrom, dateTo));
    } catch (validationError) {
      setError(validationError.message);
    }
  };

  const clearDateRange = () => {
    setDateFrom("");
    setDateTo("");
    setAppliedDates({});
    setError("");
  };

  const downloadExport = async ({ resource, label }) => {
    setExporting(resource);
    setExportError("");
    setNotice("");
    try {
      const params =
        resource === "sales-orders" || resource === "purchase-orders"
          ? appliedDates
          : {};
      const { blob, filename } = await exportsApi.download(resource, params);
      triggerCsvDownload(blob, filename);
      setNotice(`${label} CSV download started.`);
    } catch (requestError) {
      setExportError(extractApiError(requestError));
    } finally {
      setExporting("");
    }
  };

  const viewState = getReportsViewState({ loading, error, reports });

  return (
    <section className="space-y-6">
      <div>
        <p className="text-sm font-medium text-indigo-700">Business intelligence</p>
        <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950">
          Reports
        </h2>
        <p className="mt-1 text-sm text-slate-500">
          Read-only summaries based on recorded business activity.
        </p>
      </div>

      <form
        className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-end"
        onSubmit={applyDateRange}
      >
        <label className="text-sm font-medium text-slate-700">
          Order date from
          <input
            type="date"
            value={dateFrom}
            onChange={(event) => setDateFrom(event.target.value)}
            className="mt-1.5 block rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <label className="text-sm font-medium text-slate-700">
          Order date to
          <input
            type="date"
            value={dateTo}
            onChange={(event) => setDateTo(event.target.value)}
            className="mt-1.5 block rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <div className="flex gap-2">
          <button
            type="submit"
            className="rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Apply dates
          </button>
          <button
            type="button"
            onClick={clearDateRange}
            disabled={!dateFrom && !dateTo && Object.keys(appliedDates).length === 0}
            className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Clear
          </button>
        </div>
        <p className="text-xs text-slate-500 sm:ml-auto">
          Inclusive UTC calendar dates; applies to order reports.
        </p>
      </form>

      <ErrorAlert message={error} onRetry={loadReports} />
      {notice && (
        <p role="status" className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800">
          {notice}
        </p>
      )}
      <ErrorAlert message={exportError} />

      {viewState === "loading" ? (
        <LoadingState message="Loading business reports..." />
      ) : viewState === "error" ? (
        <div className="rounded-2xl border border-slate-200 bg-white px-6 py-10 text-center text-sm text-slate-500">
          Reports could not be loaded. Use Retry to try again.
        </div>
      ) : viewState === "empty" ? (
        <div className="rounded-2xl border border-slate-200 bg-white px-6 py-10 text-center text-sm text-slate-500">
          No report data is available.
        </div>
      ) : (
        <>
          <section className="space-y-3">
            <h3 className="font-semibold text-slate-900">Inventory overview</h3>
            <div className="grid gap-3 sm:grid-cols-2 xl:grid-cols-5">
              <SummaryCard label="Total products" value={reports.inventory.total_products} />
              <SummaryCard label="Active products" value={reports.inventory.active_products} />
              <SummaryCard label="Inventory records" value={reports.inventory.inventory_records} />
              <SummaryCard label="Low-stock items" value={reports.inventory.low_stock_items} detail="At or below reorder level" />
              <SummaryCard label="Out of stock" value={reports.inventory.out_of_stock_items} />
            </div>
          </section>

          <div className="grid gap-4 xl:grid-cols-2">
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="font-semibold text-slate-900">Sales summary</h3>
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <SummaryCard label="Sales orders" value={reports.sales.total_orders} />
                <SummaryCard
                  label="Completed sales value"
                  value={formatMoney(reports.sales.completed_sales_value)}
                  detail="Shipped orders only; cancelled orders excluded"
                />
              </div>
              <StatusBreakdown counts={reports.sales.status_counts} />
            </section>
            <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
              <h3 className="font-semibold text-slate-900">Purchase summary</h3>
              <div className="mt-4 grid gap-3 sm:grid-cols-2">
                <SummaryCard label="Purchase orders" value={reports.purchases.total_orders} />
                <SummaryCard
                  label="Received purchase value"
                  value={formatMoney(reports.purchases.received_purchase_value)}
                  detail="Received orders only; cancelled orders excluded"
                />
              </div>
              <StatusBreakdown counts={reports.purchases.status_counts} />
            </section>
          </div>

          <section className="rounded-2xl border border-slate-200 bg-white shadow-xs">
            <div className="flex items-center gap-2 border-b border-slate-100 px-5 py-4">
              <FileBarChart className="h-4 w-4 text-indigo-600" />
              <h3 className="font-semibold text-slate-900">Top-selling products</h3>
              <span className="ml-auto text-xs text-slate-500">Shipped sales only</span>
            </div>
            {reports.topProducts.length === 0 ? (
              <p className="px-5 py-8 text-center text-sm text-slate-500">
                No shipped sales are recorded for this date range.
              </p>
            ) : (
              <div className="overflow-x-auto">
                <table className="w-full min-w-[500px] text-left text-sm">
                  <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                    <tr>
                      <th className="px-5 py-3 font-semibold">Product</th>
                      <th className="px-5 py-3 font-semibold">SKU</th>
                      <th className="px-5 py-3 font-semibold">Units sold</th>
                      <th className="px-5 py-3 font-semibold">Sales value</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100">
                    {reports.topProducts.map((product) => (
                      <tr key={product.product_id}>
                        <td className="px-5 py-3 font-medium text-slate-900">
                          {product.name}
                        </td>
                        <td className="px-5 py-3 text-slate-600">{product.sku}</td>
                        <td className="px-5 py-3 text-slate-700">{product.units_sold}</td>
                        <td className="px-5 py-3 text-slate-800">
                          {formatMoney(product.sales_value)}
                        </td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </section>

          <div className="grid gap-4 xl:grid-cols-2">
            <RecentOrders title="Recent sales orders" rows={reports.recentSales} />
            <RecentOrders title="Recent purchase orders" rows={reports.recentPurchases} />
          </div>
        </>
      )}

      <section className="rounded-2xl border border-slate-200 bg-white p-5 shadow-xs">
        <div className="mb-4">
          <h3 className="font-semibold text-slate-900">CSV exports</h3>
          <p className="mt-1 text-sm text-slate-500">
            Exports include all matching records. Date filters apply to order exports.
          </p>
        </div>
        <div className="grid gap-2 sm:grid-cols-2 lg:grid-cols-3">
          {exports.map((item) => (
            <button
              key={item.resource}
              type="button"
              onClick={() => downloadExport(item)}
              disabled={Boolean(exporting)}
              className="inline-flex items-center justify-between gap-3 rounded-xl border border-slate-200 px-4 py-3 text-left text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span>
                {exporting === item.resource ? "Preparing..." : `${item.label} CSV`}
              </span>
              <Download className="h-4 w-4 shrink-0" />
            </button>
          ))}
        </div>
      </section>
    </section>
  );
}
