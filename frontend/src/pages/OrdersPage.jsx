import { useCallback, useEffect, useMemo, useState } from "react";
import { Eye, Plus, Trash2 } from "lucide-react";
import { extractApiError } from "../api/client";
import {
  customersApi,
  productsApi,
  purchaseOrderItemsApi,
  purchaseOrdersApi,
  salesOrderItemsApi,
  salesOrdersApi,
  suppliersApi,
} from "../api/services";
import ErrorAlert from "../components/ErrorAlert";
import LoadingState from "../components/LoadingState";
import Modal from "../components/Modal";
import PagedSearchSelect from "../components/PagedSearchSelect";
import { useAuth } from "../contexts/AuthContext";
import { getListState, getPaginationState } from "../api/listing";

const orderConfig = {
  sales: {
    title: "Sales Orders",
    partyLabel: "Customer",
    partyField: "customer_id",
    partyNameField: "full_name",
    partyApi: customersApi,
    orderApi: salesOrdersApi,
    itemApi: salesOrderItemsApi,
    itemParentField: "sales_order_id",
    itemAmountField: "unit_price",
    statuses: ["pending", "confirmed", "shipped", "cancelled"],
    transitions: {
      pending: ["confirmed", "shipped", "cancelled"],
      confirmed: ["shipped", "cancelled"],
      shipped: [],
      cancelled: [],
    },
    amountLabel: "Unit price",
  },
  purchase: {
    title: "Purchase Orders",
    partyLabel: "Supplier",
    partyField: "supplier_id",
    partyNameField: "company_name",
    partyApi: suppliersApi,
    orderApi: purchaseOrdersApi,
    itemApi: purchaseOrderItemsApi,
    itemParentField: "purchase_order_id",
    itemAmountField: "unit_cost",
    statuses: ["pending", "approved", "received", "cancelled"],
    transitions: {
      pending: ["approved", "received", "cancelled"],
      approved: ["received", "cancelled"],
      received: [],
      cancelled: [],
    },
    amountLabel: "Unit cost",
  },
};

function formatMoney(value) {
  return new Intl.NumberFormat(undefined, {
    style: "currency",
    currency: "USD",
  }).format(Number(value || 0));
}

function formatDate(value) {
  if (!value) return "—";
  const date = new Date(value);
  return Number.isNaN(date.getTime()) ? value : date.toLocaleDateString();
}

export default function OrdersPage({ kind }) {
  const config = orderConfig[kind];
  const { canManageOperations } = useAuth();
  const [orders, setOrders] = useState([]);
  const [parties, setParties] = useState([]);
  const [products, setProducts] = useState([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [searchInput, setSearchInput] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [createOpen, setCreateOpen] = useState(false);
  const [createValues, setCreateValues] = useState({ partyId: "", orderNumber: "" });
  const [creating, setCreating] = useState(false);
  const [detailOpen, setDetailOpen] = useState(false);
  const [detailLoading, setDetailLoading] = useState(false);
  const [detailError, setDetailError] = useState("");
  const [selectedOrder, setSelectedOrder] = useState(null);
  const [newItem, setNewItem] = useState({
    productId: "",
    quantity: "1",
    amount: "",
  });
  const [addingItem, setAddingItem] = useState(false);
  const [editingItem, setEditingItem] = useState(null);
  const [savingItem, setSavingItem] = useState(false);
  const [removingItemId, setRemovingItemId] = useState(null);
  const [statusValue, setStatusValue] = useState("");
  const [savingStatus, setSavingStatus] = useState(false);
  const limit = 10;

  const partyById = useMemo(
    () => new Map(parties.map((party) => [party.id, party])),
    [parties]
  );
  const productById = useMemo(
    () => new Map(products.map((product) => [product.id, product])),
    [products]
  );

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const orderResult = await config.orderApi.list({
        skip,
        limit,
        search: search || undefined,
        status: statusFilter || undefined,
      });
      const partyIds = [...new Set(
        orderResult.items.map((order) => order[config.partyField])
      )];
      const partyResult = await Promise.all(
        partyIds.map((partyId) => config.partyApi.getById(partyId))
      );
      setOrders(orderResult.items);
      setTotal(orderResult.total);
      setParties(partyResult);
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setLoading(false);
    }
  }, [config, limit, search, skip, statusFilter]);

  useEffect(() => {
    loadOrders();
  }, [loadOrders]);

  const loadDetails = useCallback(
    async (orderId) => {
      setDetailLoading(true);
      setDetailError("");
      try {
        const order = await config.orderApi.getDetails(orderId);
        const productIds = [...new Set(order.items.map((item) => item.product_id))];
        const productRecords = await Promise.all(
          productIds.map((productId) => productsApi.getById(productId))
        );
        setProducts(productRecords);
        setSelectedOrder(order);
        setStatusValue(order.status);
      } catch (requestError) {
        setDetailError(extractApiError(requestError));
      } finally {
        setDetailLoading(false);
      }
    },
    [config]
  );

  const showDetails = async (orderId) => {
    setDetailOpen(true);
    setSelectedOrder(null);
    setEditingItem(null);
    setDetailError("");
    await loadDetails(orderId);
  };

  const createOrder = async (event) => {
    event.preventDefault();
    setCreating(true);
    setError("");
    setNotice("");
    try {
      await config.orderApi.create({
        [config.partyField]: Number(createValues.partyId),
        order_number: createValues.orderNumber.trim(),
      });
      setNotice(`${config.title.slice(0, -1)} created in pending status.`);
      setCreateOpen(false);
      setCreateValues({ partyId: "", orderNumber: "" });
      if (skip !== 0) setSkip(0);
      else await loadOrders();
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setCreating(false);
    }
  };

  const updateStatus = async (event) => {
    event.preventDefault();
    if (!selectedOrder || statusValue === selectedOrder.status) return;
    const confirmation =
      statusValue === "shipped"
        ? "Shipping this order will reduce inventory. Continue?"
        : statusValue === "received"
          ? "Receiving this order will increase inventory. Continue?"
          : statusValue === "cancelled"
            ? "Cancel this order? Inventory will not be changed."
            : `Change order status to ${statusValue}?`;
    if (!window.confirm(confirmation)) return;
    setSavingStatus(true);
    setDetailError("");
    setNotice("");
    try {
      await config.orderApi.update(selectedOrder.id, { status: statusValue });
      setNotice("Order status updated.");
      await loadDetails(selectedOrder.id);
      await loadOrders();
    } catch (requestError) {
      setDetailError(extractApiError(requestError));
    } finally {
      setSavingStatus(false);
    }
  };

  const addItem = async (event) => {
    event.preventDefault();
    setAddingItem(true);
    setDetailError("");
    setNotice("");
    const payload = {
      [config.itemParentField]: selectedOrder.id,
      product_id: Number(newItem.productId),
      quantity: Number(newItem.quantity),
    };
    if (newItem.amount !== "") {
      payload[config.itemAmountField] = Number(newItem.amount);
    }
    try {
      await config.itemApi.create(payload);
      setNotice("Order item added. The backend recalculated the order total.");
      setNewItem({ productId: "", quantity: "1", amount: "" });
      await loadDetails(selectedOrder.id);
      await loadOrders();
    } catch (requestError) {
      setDetailError(extractApiError(requestError));
    } finally {
      setAddingItem(false);
    }
  };

  const startItemEdit = (item) => {
    setEditingItem({
      id: item.id,
      quantity: String(item.quantity),
      amount: String(item[config.itemAmountField]),
    });
  };

  const updateItem = async (event) => {
    event.preventDefault();
    setSavingItem(true);
    setDetailError("");
    setNotice("");
    try {
      await config.itemApi.update(editingItem.id, {
        quantity: Number(editingItem.quantity),
        [config.itemAmountField]: Number(editingItem.amount),
      });
      setNotice("Order item updated. The backend recalculated the order total.");
      setEditingItem(null);
      await loadDetails(selectedOrder.id);
      await loadOrders();
    } catch (requestError) {
      setDetailError(extractApiError(requestError));
    } finally {
      setSavingItem(false);
    }
  };

  const removeItem = async (item) => {
    if (!window.confirm("Remove this item from the order?")) return;
    setRemovingItemId(item.id);
    setDetailError("");
    setNotice("");
    try {
      await config.itemApi.remove(item.id);
      setNotice("Order item removed. The backend recalculated the order total.");
      if (editingItem?.id === item.id) setEditingItem(null);
      await loadDetails(selectedOrder.id);
      await loadOrders();
    } catch (requestError) {
      setDetailError(extractApiError(requestError));
    } finally {
      setRemovingItemId(null);
    }
  };

  const { pageNumber, pageCount, firstItem, lastItem, hasPrevious, hasNext } =
    getPaginationState({ skip, total, limit });
  const listState = getListState({ loading, error, items: orders });
  const hasActiveFilters = Boolean(search || statusFilter);
  const availableStatuses = selectedOrder
    ? [
        selectedOrder.status,
        ...(config.transitions[selectedOrder.status] || []),
      ]
    : [];
  const mutableItemStatuses =
    kind === "sales" ? ["pending", "confirmed"] : ["pending", "approved"];
  const canEditOrderItems =
    canManageOperations &&
    selectedOrder &&
    mutableItemStatuses.includes(selectedOrder.status);

  const submitSearch = (event) => {
    event.preventDefault();
    setSearch(searchInput.trim());
    setSkip(0);
  };

  const clearFilters = () => {
    setSearchInput("");
    setSearch("");
    setStatusFilter("");
    setSkip(0);
  };

  return (
    <section className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-indigo-700">Order management</p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950">
            {config.title}
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Review orders, manage line items, and update the documented order status.
          </p>
        </div>
        {canManageOperations && (
          <button
            type="button"
            onClick={() => {
              setCreateValues({ partyId: "", orderNumber: "" });
              setError("");
              setCreateOpen(true);
            }}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Create order
          </button>
        )}
      </div>

      {notice && (
        <p
          role="status"
          className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
        >
          {notice}
        </p>
      )}
      <ErrorAlert message={error} onRetry={loadOrders} />

      <form
        className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-end"
        onSubmit={submitSearch}
      >
        <label className="min-w-0 flex-1 text-sm font-medium text-slate-700">
          Search orders
          <input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder={`Search order number or ${config.partyLabel.toLowerCase()}`}
            maxLength={100}
            className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <label className="text-sm font-medium text-slate-700 sm:min-w-44">
          Status
          <select
            value={statusFilter}
            onChange={(event) => {
              setStatusFilter(event.target.value);
              setSkip(0);
            }}
            className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 font-normal capitalize outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          >
            <option value="">All statuses</option>
            {config.statuses.map((status) => (
              <option key={status} value={status}>
                {status}
              </option>
            ))}
          </select>
        </label>
        <div className="flex gap-2">
          <button
            type="submit"
            className="rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            Search
          </button>
          <button
            type="button"
            onClick={clearFilters}
            disabled={!searchInput && !hasActiveFilters}
            className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Clear
          </button>
        </div>
      </form>

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        {listState === "loading" ? (
          <LoadingState message={`Loading ${config.title.toLowerCase()}...`} />
        ) : listState === "error" ? (
          <div className="px-6 py-10 text-center text-sm text-slate-500">
            {config.title} could not be loaded. Use Retry to try again.
          </div>
        ) : listState === "empty" ? (
          <div className="px-6 py-14 text-center">
            <h3 className="font-semibold text-slate-800">No orders yet</h3>
            <p className="mt-1 text-sm text-slate-500">
              {hasActiveFilters
                ? "Try changing or clearing the search and status filter."
                : canManageOperations
                  ? "Create an order to begin tracking this workflow."
                  : "Orders will appear here when they are created."}
            </p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[760px] text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3 font-semibold">Order</th>
                    <th className="px-5 py-3 font-semibold">{config.partyLabel}</th>
                    <th className="px-5 py-3 font-semibold">Status</th>
                    <th className="px-5 py-3 font-semibold">Total</th>
                    <th className="px-5 py-3 font-semibold">Date</th>
                    <th className="px-5 py-3 text-right font-semibold">Details</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {orders.map((order) => {
                    const party = partyById.get(order[config.partyField]);
                    return (
                      <tr key={order.id} className="hover:bg-slate-50/70">
                        <td className="px-5 py-3.5 font-semibold text-slate-900">
                          {order.order_number}
                        </td>
                        <td className="px-5 py-3.5 text-slate-700">
                          {party?.[config.partyNameField] ||
                            `${config.partyLabel} #${order[config.partyField]}`}
                        </td>
                        <td className="px-5 py-3.5">
                          <span className="rounded-full bg-slate-100 px-2.5 py-1 text-xs font-medium capitalize text-slate-700">
                            {order.status}
                          </span>
                        </td>
                        <td className="px-5 py-3.5 font-medium text-slate-800">
                          {formatMoney(order.total_amount)}
                        </td>
                        <td className="px-5 py-3.5 text-slate-600">
                          {formatDate(order.order_date)}
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          <button
                            type="button"
                            onClick={() => showDetails(order.id)}
                            className="inline-flex items-center gap-1.5 rounded-lg px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                          >
                            <Eye className="h-3.5 w-3.5" />
                            View
                          </button>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
            <div className="flex flex-col justify-between gap-3 border-t border-slate-100 px-5 py-3 text-sm text-slate-500 sm:flex-row sm:items-center">
              <span>
                Showing {firstItem}–{lastItem} of {total}
              </span>
              <div className="flex items-center gap-2">
                <button
                  type="button"
                  disabled={!hasPrevious}
                  onClick={() => setSkip((current) => Math.max(0, current - limit))}
                  className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                >
                  Previous
                </button>
                <span>Page {pageNumber} of {pageCount}</span>
                <button
                  type="button"
                  disabled={!hasNext}
                  onClick={() => setSkip((current) => current + limit)}
                  className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      <Modal
        isOpen={createOpen}
        title={`Create ${config.title.slice(0, -1)}`}
        onClose={() => {
          if (!creating) setCreateOpen(false);
        }}
      >
        <form className="space-y-4" onSubmit={createOrder}>
          <ErrorAlert message={error} />
          <PagedSearchSelect
            label={config.partyLabel}
            api={config.partyApi}
            value={createValues.partyId}
            getOptionLabel={(party) => party[config.partyNameField]}
            onChange={(partyId, party) => {
              setCreateValues((current) => ({ ...current, partyId }));
              if (party) {
                setParties((current) => [
                  ...current.filter((item) => item.id !== party.id),
                  party,
                ]);
              }
            }}
            required
          />
          <label className="block text-sm font-medium text-slate-700">
            Order number
            <input
              required
              maxLength={50}
              value={createValues.orderNumber}
              onChange={(event) =>
                setCreateValues((current) => ({
                  ...current,
                  orderNumber: event.target.value,
                }))
              }
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
          </label>
          <p className="text-xs text-slate-500">
            New orders are created in pending status. Add line items from the order details.
          </p>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              disabled={creating}
              className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creating || !createValues.partyId}
              className="rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {creating ? "Creating..." : "Create order"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={detailOpen}
        title={selectedOrder?.order_number || "Order details"}
        onClose={() => {
          if (!savingStatus && !addingItem && !savingItem) {
            setDetailOpen(false);
            setSelectedOrder(null);
            setEditingItem(null);
          }
        }}
        maxWidth="max-w-5xl"
      >
        {detailLoading ? (
          <LoadingState message="Loading order details..." />
        ) : selectedOrder ? (
          <div className="space-y-6">
            <ErrorAlert message={detailError} />
            {notice && (
              <p
                role="status"
                className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
              >
                {notice}
              </p>
            )}
            <div className="grid gap-4 rounded-xl bg-slate-50 p-4 sm:grid-cols-3">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {config.partyLabel}
                </p>
                <p className="mt-1 font-medium text-slate-900">
                  {partyById.get(selectedOrder[config.partyField])?.[
                    config.partyNameField
                  ] || `#${selectedOrder[config.partyField]}`}
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Status
                </p>
                <p className="mt-1 font-medium capitalize text-slate-900">
                  {selectedOrder.status}
                </p>
              </div>
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  Total (from backend)
                </p>
                <p className="mt-1 font-semibold text-slate-900">
                  {formatMoney(selectedOrder.total_amount)}
                </p>
              </div>
            </div>

            {canManageOperations && availableStatuses.length > 1 && (
              <form
                className="flex flex-col gap-3 sm:flex-row sm:items-end"
                onSubmit={updateStatus}
              >
                <label className="block flex-1 text-sm font-medium text-slate-700">
                  Update status
                  <select
                    value={statusValue}
                    onChange={(event) => setStatusValue(event.target.value)}
                    className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 font-normal capitalize outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                  >
                    {availableStatuses.map((status) => (
                      <option key={status} value={status}>
                        {status}
                      </option>
                    ))}
                  </select>
                </label>
                <button
                  type="submit"
                  disabled={
                    savingStatus ||
                    !statusValue ||
                    statusValue === selectedOrder.status
                  }
                  className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  {savingStatus ? "Updating..." : "Save status"}
                </button>
              </form>
            )}

            <div>
              <div className="mb-3 flex items-center justify-between gap-3">
                <h3 className="font-semibold text-slate-900">Order items</h3>
                <span className="text-sm text-slate-500">
                  {selectedOrder.items.length} item(s)
                </span>
              </div>
              {selectedOrder.items.length === 0 ? (
                <p className="rounded-xl border border-dashed border-slate-300 px-4 py-8 text-center text-sm text-slate-500">
                  This order has no items yet.
                </p>
              ) : (
                <div className="overflow-x-auto rounded-xl border border-slate-200">
                  <table className="w-full min-w-[680px] text-left text-sm">
                    <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                      <tr>
                        <th className="px-4 py-3 font-semibold">Product</th>
                        <th className="px-4 py-3 font-semibold">Quantity</th>
                        <th className="px-4 py-3 font-semibold">{config.amountLabel}</th>
                        <th className="px-4 py-3 font-semibold">Subtotal</th>
                        {canEditOrderItems && (
                          <th className="px-4 py-3 text-right font-semibold">Actions</th>
                        )}
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {selectedOrder.items.map((item) => (
                        <tr key={item.id}>
                          <td className="px-4 py-3 text-slate-800">
                            {productById.get(item.product_id)?.name ||
                              `Product #${item.product_id}`}
                          </td>
                          <td className="px-4 py-3 text-slate-700">{item.quantity}</td>
                          <td className="px-4 py-3 text-slate-700">
                            {formatMoney(item[config.itemAmountField])}
                          </td>
                          <td className="px-4 py-3 font-medium text-slate-900">
                            {formatMoney(item.subtotal)}
                          </td>
                          {canEditOrderItems && (
                            <td className="px-4 py-3">
                              <div className="flex justify-end gap-1">
                                <button
                                  type="button"
                                  onClick={() => startItemEdit(item)}
                                  className="rounded-lg px-2 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                                >
                                  Edit
                                </button>
                                <button
                                  type="button"
                                  onClick={() => removeItem(item)}
                                  disabled={removingItemId === item.id}
                                  aria-label={`Remove product ${item.product_id}`}
                                  className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50 disabled:opacity-50"
                                >
                                  <Trash2 className="h-4 w-4" />
                                </button>
                              </div>
                            </td>
                          )}
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            {canEditOrderItems && editingItem && (
              <form
                className="space-y-3 rounded-xl border border-indigo-100 bg-indigo-50/50 p-4"
                onSubmit={updateItem}
              >
                <h4 className="text-sm font-semibold text-slate-900">Edit order item</h4>
                <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
                  <label className="text-sm text-slate-700">
                    Quantity
                    <input
                      type="number"
                      required
                      min="1"
                      step="1"
                      value={editingItem.quantity}
                      onChange={(event) =>
                        setEditingItem((current) => ({
                          ...current,
                          quantity: event.target.value,
                        }))
                      }
                      className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2"
                    />
                  </label>
                  <label className="text-sm text-slate-700">
                    {config.amountLabel}
                    <input
                      type="number"
                      required
                      min="0"
                      step="0.01"
                      value={editingItem.amount}
                      onChange={(event) =>
                        setEditingItem((current) => ({
                          ...current,
                          amount: event.target.value,
                        }))
                      }
                      className="mt-1 block w-full rounded-lg border border-slate-300 px-3 py-2"
                    />
                  </label>
                  <div className="flex items-end gap-2">
                    <button
                      type="submit"
                      disabled={savingItem}
                      className="rounded-lg bg-indigo-600 px-3 py-2 text-sm font-semibold text-white disabled:opacity-50"
                    >
                      {savingItem ? "Saving..." : "Save"}
                    </button>
                    <button
                      type="button"
                      onClick={() => setEditingItem(null)}
                      disabled={savingItem}
                      className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700"
                    >
                      Cancel
                    </button>
                  </div>
                </div>
              </form>
            )}

            {canEditOrderItems && (
              <form
                className="space-y-3 border-t border-slate-100 pt-5"
                onSubmit={addItem}
              >
                <h3 className="font-semibold text-slate-900">Add order item</h3>
                <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-4">
                  <div className="lg:col-span-2">
                    <PagedSearchSelect
                      label="Product"
                      api={productsApi}
                      value={newItem.productId}
                      getOptionLabel={(product) => `${product.name} (${product.sku})`}
                      onChange={(productId, product) => {
                        setNewItem((current) => ({
                          ...current,
                          productId,
                          amount:
                            kind === "sales" ? String(product?.price ?? "") : "",
                        }));
                        if (product) {
                          setProducts((current) => [
                            ...current.filter((item) => item.id !== product.id),
                            product,
                          ]);
                        }
                      }}
                      required
                    />
                  </div>
                  <label className="text-sm font-medium text-slate-700">
                    Quantity
                    <input
                      type="number"
                      min="1"
                      step="1"
                      required
                      value={newItem.quantity}
                      onChange={(event) =>
                        setNewItem((current) => ({
                          ...current,
                          quantity: event.target.value,
                        }))
                      }
                      className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                    />
                  </label>
                  <label className="text-sm font-medium text-slate-700">
                    {config.amountLabel}
                    <input
                      type="number"
                      min="0"
                      step="0.01"
                      required={kind === "purchase"}
                      value={newItem.amount}
                      onChange={(event) =>
                        setNewItem((current) => ({
                          ...current,
                          amount: event.target.value,
                        }))
                      }
                      placeholder={kind === "sales" ? "Uses product price" : "Required"}
                      className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                    />
                  </label>
                </div>
                <button
                  type="submit"
                  disabled={addingItem || !newItem.productId}
                  className="inline-flex items-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  <Plus className="h-4 w-4" />
                  {addingItem ? "Adding..." : "Add item"}
                </button>
              </form>
            )}
          </div>
        ) : (
          <ErrorAlert message={detailError || "Order details could not be loaded."} />
        )}
      </Modal>
    </section>
  );
}
