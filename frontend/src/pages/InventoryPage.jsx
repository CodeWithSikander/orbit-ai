import { useCallback, useEffect, useMemo, useState } from "react";
import { Boxes, Plus, Search } from "lucide-react";
import { useSearchParams } from "react-router-dom";
import { extractApiError } from "../api/client";
import { inventoryApi, productsApi } from "../api/services";
import ErrorAlert from "../components/ErrorAlert";
import LoadingState from "../components/LoadingState";
import Modal from "../components/Modal";
import PagedSearchSelect from "../components/PagedSearchSelect";
import { useAuth } from "../contexts/AuthContext";
import { getListState, getPaginationState } from "../api/listing";

export default function InventoryPage() {
  const { canManageOperations } = useAuth();
  const [searchParams, setSearchParams] = useSearchParams();
  const [records, setRecords] = useState([]);
  const [products, setProducts] = useState([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [selected, setSelected] = useState(null);
  const [createOpen, setCreateOpen] = useState(false);
  const [creatingRecord, setCreatingRecord] = useState(false);
  const [createValues, setCreateValues] = useState({
    productId: "",
    quantity: "0",
    reorderLevel: "10",
    warehouseLocation: "",
  });
  const [reorderLevel, setReorderLevel] = useState("");
  const [warehouseLocation, setWarehouseLocation] = useState("");
  const [direction, setDirection] = useState("increase");
  const [adjustmentQuantity, setAdjustmentQuantity] = useState("");
  const [savingReorder, setSavingReorder] = useState(false);
  const [adjustingStock, setAdjustingStock] = useState(false);
  const lowStockOnly = searchParams.get("view") === "low-stock";
  const stockFilter = searchParams.get("stock") || (lowStockOnly ? "low" : "");
  const appliedSearch = searchParams.get("search") || "";
  const [searchInput, setSearchInput] = useState(appliedSearch);
  const limit = 10;

  useEffect(() => {
    setSearchInput(appliedSearch);
  }, [appliedSearch]);

  const productById = useMemo(
    () => new Map(products.map((product) => [product.id, product])),
    [products]
  );

  const loadInventory = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const inventory = await inventoryApi.list({
        skip,
        limit,
        search: appliedSearch || undefined,
        stock: stockFilter || undefined,
      });
      const productResult = await Promise.all(
        inventory.items.map((record) => productsApi.getById(record.product_id))
      );
      setRecords(inventory.items);
      setTotal(inventory.total);
      setProducts(productResult);
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setLoading(false);
    }
  }, [appliedSearch, limit, skip, stockFilter]);

  useEffect(() => {
    loadInventory();
  }, [loadInventory]);

  const submitSearch = (event) => {
    event.preventDefault();
    setSkip(0);
    const next = new URLSearchParams(searchParams);
    const search = searchInput.trim();
    if (search) next.set("search", search);
    else next.delete("search");
    setSearchParams(next);
  };

  const updateStockFilter = (value) => {
    setSkip(0);
    const next = new URLSearchParams(searchParams);
    next.delete("view");
    if (value) next.set("stock", value);
    else next.delete("stock");
    setSearchParams(next);
  };

  const clearFilters = () => {
    setSkip(0);
    setSearchInput("");
    const next = new URLSearchParams(searchParams);
    next.delete("search");
    next.delete("stock");
    next.delete("view");
    setSearchParams(next);
  };

  const openManage = (record) => {
    setSelected(record);
    setReorderLevel(String(record.reorder_level));
    setWarehouseLocation(record.warehouse_location || "");
    setDirection("increase");
    setAdjustmentQuantity("");
    setNotice("");
    setError("");
  };

  const saveInventorySettings = async (event) => {
    event.preventDefault();
    setSavingReorder(true);
    setError("");
    setNotice("");
    try {
      const updated = await inventoryApi.update(selected.id, {
        reorder_level: Number(reorderLevel),
        warehouse_location: warehouseLocation.trim() || null,
      });
      setSelected(updated);
      setNotice("Inventory settings updated.");
      await loadInventory();
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setSavingReorder(false);
    }
  };

  const adjustStock = async (event) => {
    event.preventDefault();
    const quantity = Number(adjustmentQuantity);
    const adjustedQuantity =
      direction === "increase"
        ? selected.quantity + quantity
        : selected.quantity - quantity;
    if (
      !window.confirm(
        `Adjust stock from ${selected.quantity} to ${adjustedQuantity}?`
      )
    ) {
      return;
    }
    setAdjustingStock(true);
    setError("");
    setNotice("");
    try {
      const updated = await inventoryApi.adjustStock(selected.product_id, {
        direction,
        quantity,
      });
      setRecords((current) =>
        current.map((record) => (record.id === updated.id ? updated : record))
      );
      setSelected(updated);
      setNotice(`Stock ${direction === "increase" ? "increased" : "reduced"}.`);
      setAdjustmentQuantity("");
      await loadInventory();
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setAdjustingStock(false);
    }
  };

  const createInventoryRecord = async (event) => {
    event.preventDefault();
    setCreatingRecord(true);
    setError("");
    setNotice("");
    try {
      await inventoryApi.create({
        product_id: Number(createValues.productId),
        quantity: Number(createValues.quantity),
        reorder_level: Number(createValues.reorderLevel),
        warehouse_location: createValues.warehouseLocation.trim() || null,
      });
      setNotice("Inventory record created.");
      setCreateOpen(false);
      setCreateValues({
        productId: "",
        quantity: "0",
        reorderLevel: "10",
        warehouseLocation: "",
      });
      await loadInventory();
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setCreatingRecord(false);
    }
  };

  const { pageNumber, pageCount, firstItem, lastItem, hasPrevious, hasNext } =
    getPaginationState({ skip, total, limit });
  const listState = getListState({ loading, error, items: records });

  return (
    <section className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-indigo-700">Stock control</p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950">
            Inventory
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Review on-hand quantities, reorder levels, and stock adjustments.
          </p>
        </div>
        {canManageOperations && (
          <button
            type="button"
            onClick={() => {
              setError("");
              setNotice("");
              setCreateOpen(true);
            }}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            Add inventory record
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
      <ErrorAlert message={error} onRetry={loadInventory} />

      <form
        className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-end"
        onSubmit={submitSearch}
      >
        <label className="min-w-0 flex-1 text-sm font-medium text-slate-700">
          Search inventory
          <input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder="Search product, SKU, or location"
            maxLength={100}
            className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        <label className="text-sm font-medium text-slate-700 sm:min-w-44">
          Stock
          <select
            value={stockFilter}
            onChange={(event) => updateStockFilter(event.target.value)}
            className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          >
            <option value="">All stock</option>
            <option value="low">Low stock</option>
            <option value="in-stock">In stock</option>
            <option value="out-of-stock">Out of stock</option>
          </select>
        </label>
        <div className="flex gap-2">
          <button
            type="submit"
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Search className="h-4 w-4" />
            Search
          </button>
          <button
            type="button"
            onClick={clearFilters}
            disabled={!searchInput && !appliedSearch && !stockFilter}
            className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
          >
            Clear
          </button>
        </div>
      </form>

      <div className="overflow-hidden rounded-2xl border border-slate-200 bg-white shadow-xs">
        {listState === "loading" ? (
          <LoadingState message="Loading inventory..." />
        ) : listState === "error" ? (
          <div className="px-6 py-10 text-center text-sm text-slate-500">
            Inventory could not be loaded. Use Retry to try again.
          </div>
        ) : listState === "empty" ? (
          <div className="px-6 py-14 text-center">
            <Boxes className="mx-auto h-8 w-8 text-slate-300" />
            <h3 className="mt-3 font-semibold text-slate-800">
              {stockFilter === "low" ? "No low-stock items" : "No inventory records"}
            </h3>
            <p className="mt-1 text-sm text-slate-500">
              {appliedSearch || stockFilter
                ? "Try changing or clearing the search and stock filter."
                : "Inventory records appear here once they are created for products."}
            </p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[700px] text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    <th className="px-5 py-3 font-semibold">Product</th>
                    <th className="px-5 py-3 font-semibold">On hand</th>
                    <th className="px-5 py-3 font-semibold">Reorder level</th>
                    <th className="px-5 py-3 font-semibold">Location</th>
                    <th className="px-5 py-3 text-right font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {records.map((record) => {
                    const product = productById.get(record.product_id);
                    const isLow = record.quantity <= record.reorder_level;
                    return (
                      <tr key={record.id} className="hover:bg-slate-50/70">
                        <td className="px-5 py-3.5">
                          <p className="font-medium text-slate-900">
                            {product?.name || `Product #${record.product_id}`}
                          </p>
                          {product && (
                            <p className="mt-0.5 text-xs text-slate-500">{product.sku}</p>
                          )}
                        </td>
                        <td className="px-5 py-3.5">
                          <span
                            className={`font-semibold ${
                              isLow ? "text-amber-700" : "text-slate-800"
                            }`}
                          >
                            {record.quantity}
                          </span>
                          {isLow && (
                            <span className="ml-2 rounded-full bg-amber-100 px-2 py-0.5 text-xs font-medium text-amber-800">
                              Low
                            </span>
                          )}
                        </td>
                        <td className="px-5 py-3.5 text-slate-700">
                          {record.reorder_level}
                        </td>
                        <td className="px-5 py-3.5 text-slate-600">
                          {record.warehouse_location || "—"}
                        </td>
                        <td className="px-5 py-3.5 text-right">
                          {canManageOperations && (
                            <button
                              type="button"
                              onClick={() => openManage(record)}
                              className="rounded-lg px-3 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                            >
                              Manage stock
                            </button>
                          )}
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
        title="Create inventory record"
        onClose={() => {
          if (!creatingRecord) setCreateOpen(false);
        }}
      >
        <form className="space-y-4" onSubmit={createInventoryRecord}>
          <ErrorAlert message={error} />
          <PagedSearchSelect
            label="Product"
            api={productsApi}
            value={createValues.productId}
            getOptionLabel={(product) => `${product.name} (${product.sku})`}
            onChange={(productId) =>
              setCreateValues((current) => ({ ...current, productId }))
            }
            required
          />
          <div className="grid gap-3 sm:grid-cols-2">
            <label className="text-sm font-medium text-slate-700">
              Starting quantity
              <input
                type="number"
                min="0"
                step="1"
                required
                value={createValues.quantity}
                onChange={(event) =>
                  setCreateValues((current) => ({
                    ...current,
                    quantity: event.target.value,
                  }))
                }
                className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </label>
            <label className="text-sm font-medium text-slate-700">
              Reorder level
              <input
                type="number"
                min="0"
                step="1"
                required
                value={createValues.reorderLevel}
                onChange={(event) =>
                  setCreateValues((current) => ({
                    ...current,
                    reorderLevel: event.target.value,
                  }))
                }
                className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
              />
            </label>
          </div>
          <label className="block text-sm font-medium text-slate-700">
            Warehouse location
            <input
              maxLength={100}
              value={createValues.warehouseLocation}
              onChange={(event) =>
                setCreateValues((current) => ({
                  ...current,
                  warehouseLocation: event.target.value,
                }))
              }
              className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            />
          </label>
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={() => setCreateOpen(false)}
              disabled={creatingRecord}
              className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={creatingRecord || !createValues.productId}
              className="rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
            >
              {creatingRecord ? "Creating..." : "Create record"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(selected)}
        title="Manage inventory"
        onClose={() => {
          if (!savingReorder && !adjustingStock) setSelected(null);
        }}
        maxWidth="max-w-2xl"
      >
        {selected && (
          <div className="space-y-6">
            <div className="rounded-xl bg-slate-50 p-4">
              <p className="font-semibold text-slate-900">
                {productById.get(selected.product_id)?.name ||
                  `Product #${selected.product_id}`}
              </p>
              <p className="mt-1 text-sm text-slate-600">
                Current quantity: <strong>{selected.quantity}</strong>
              </p>
            </div>
            <ErrorAlert message={error} />
            {notice && (
              <p
                role="status"
                className="rounded-xl border border-emerald-200 bg-emerald-50 px-4 py-3 text-sm text-emerald-800"
              >
                {notice}
              </p>
            )}

            <form className="space-y-3" onSubmit={saveInventorySettings}>
              <h3 className="font-semibold text-slate-900">Inventory settings</h3>
              <div className="flex flex-col gap-3 sm:flex-row">
                <input
                  type="number"
                  min="0"
                  step="1"
                  required
                  value={reorderLevel}
                  onChange={(event) => setReorderLevel(event.target.value)}
                  aria-label="Reorder level"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
                <input
                  type="text"
                  maxLength={100}
                  value={warehouseLocation}
                  onChange={(event) => setWarehouseLocation(event.target.value)}
                  aria-label="Warehouse location"
                  placeholder="Warehouse location"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
                <button
                  type="submit"
                  disabled={savingReorder}
                  className="shrink-0 rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
                >
                  {savingReorder ? "Saving..." : "Save settings"}
                </button>
              </div>
            </form>

            <form className="space-y-3 border-t border-slate-100 pt-5" onSubmit={adjustStock}>
              <h3 className="font-semibold text-slate-900">Adjust stock</h3>
              <div className="grid gap-3 sm:grid-cols-[1fr_1fr_auto]">
                <select
                  value={direction}
                  onChange={(event) => setDirection(event.target.value)}
                  aria-label="Adjustment direction"
                  className="rounded-xl border border-slate-300 bg-white px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                >
                  <option value="increase">Increase</option>
                  <option value="decrease">Decrease</option>
                </select>
                <input
                  type="number"
                  min="1"
                  step="1"
                  required
                  value={adjustmentQuantity}
                  onChange={(event) => setAdjustmentQuantity(event.target.value)}
                  placeholder="Quantity"
                  aria-label="Adjustment quantity"
                  className="rounded-xl border border-slate-300 px-3 py-2.5 outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
                <button
                  type="submit"
                  disabled={adjustingStock}
                  className="rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:opacity-50"
                >
                  {adjustingStock ? "Updating..." : "Adjust"}
                </button>
              </div>
            </form>
          </div>
        )}
      </Modal>
    </section>
  );
}
