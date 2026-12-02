import { useCallback, useEffect, useState } from "react";
import { Plus, Search, Trash2 } from "lucide-react";
import { extractApiError } from "../api/client";
import ErrorAlert from "./ErrorAlert";
import LoadingState from "./LoadingState";
import Modal from "./Modal";
import { useAuth } from "../contexts/AuthContext";
import { buildListQuery, getListState, getPaginationState } from "../api/listing";

function fieldValue(value, field) {
  if (field.type === "select" && field.booleanOptions) {
    return value === false ? "false" : "true";
  }
  return value == null ? "" : String(value);
}

function makePayload(fields, values) {
  return fields.reduce((payload, field) => {
    const value = values[field.name];
    if (field.type === "select" && field.booleanOptions) {
      payload[field.name] = value === "true";
    } else if (field.type === "number") {
      if (value !== "") payload[field.name] = Number(value);
    } else if (field.optional && value === "") {
      payload[field.name] = null;
    } else if (typeof value === "string") {
      payload[field.name] = value.trim();
    }
    return payload;
  }, {});
}

function displayValue(value, field) {
  if (value === null || value === undefined || value === "") return "—";
  if (field?.booleanOptions) return value ? "Active" : "Inactive";
  if (field?.currency) {
    return new Intl.NumberFormat(undefined, {
      style: "currency",
      currency: "USD",
    }).format(Number(value));
  }
  return String(value);
}

export default function ResourcePage({
  title,
  description,
  resourceName,
  api,
  fields,
  columns,
  createLabel,
  searchPlaceholder = `Search ${title.toLowerCase()}`,
  filters = [],
}) {
  const { canManageOperations } = useAuth();
  const [records, setRecords] = useState([]);
  const [total, setTotal] = useState(0);
  const [skip, setSkip] = useState(0);
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [filterValues, setFilterValues] = useState(() =>
    Object.fromEntries(filters.map((filter) => [filter.name, ""]))
  );
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [modalMode, setModalMode] = useState("");
  const [selectedRecord, setSelectedRecord] = useState(null);
  const [detailRecord, setDetailRecord] = useState(null);
  const [formValues, setFormValues] = useState({});
  const [submitting, setSubmitting] = useState(false);
  const [deletingId, setDeletingId] = useState(null);
  const limit = 10;

  const loadRecords = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const queryFilters = Object.fromEntries(
        filters
          .filter((filter) => filterValues[filter.name] !== "")
          .map((filter) => [
            filter.name,
            filter.type === "boolean"
              ? filterValues[filter.name] === "true"
              : filterValues[filter.name],
          ])
      );
      const result = await api.list(buildListQuery({
        skip,
        limit,
        search: appliedSearch,
        filters: queryFilters,
      }));
      setRecords(result.items);
      setTotal(result.total);
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setLoading(false);
    }
  }, [api, appliedSearch, filterValues, filters, limit, skip]);

  useEffect(() => {
    loadRecords();
  }, [loadRecords]);

  const openCreate = () => {
    setModalMode("create");
    setSelectedRecord(null);
    setFormValues(
      fields.reduce((values, field) => {
        values[field.name] = field.defaultValue ?? "";
        return values;
      }, {})
    );
    setError("");
  };

  const openEdit = (record) => {
    setModalMode("edit");
    setSelectedRecord(record);
    setFormValues(
      fields.reduce((values, field) => {
        values[field.name] = fieldValue(record[field.name], field);
        return values;
      }, {})
    );
    setError("");
  };

  const closeForm = () => {
    if (!submitting) {
      setModalMode("");
      setSelectedRecord(null);
    }
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setSubmitting(true);
    setError("");
    setNotice("");
    const payload = makePayload(fields, formValues);
    try {
      if (modalMode === "create") {
        await api.create(payload);
        setNotice(`${resourceName} created.`);
      } else {
        await api.update(selectedRecord.id, payload);
        setNotice(`${resourceName} updated.`);
      }
      setModalMode("");
      setSelectedRecord(null);
      const targetSkip = modalMode === "create" ? 0 : skip;
      if (targetSkip !== skip) setSkip(targetSkip);
      else await loadRecords();
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setSubmitting(false);
    }
  };

  const handleDelete = async (record) => {
    if (!window.confirm(`Delete this ${resourceName.toLowerCase()}?`)) return;
    setDeletingId(record.id);
    setError("");
    setNotice("");
    try {
      await api.remove(record.id);
      setNotice(`${resourceName} deleted.`);
      if (records.length === 1 && skip > 0) setSkip((current) => current - limit);
      else await loadRecords();
    } catch (requestError) {
      setError(extractApiError(requestError));
    } finally {
      setDeletingId(null);
    }
  };

  const showDetails = async (record) => {
    setDetailRecord({ loading: true });
    setError("");
    try {
      setDetailRecord(await api.getById(record.id));
    } catch (requestError) {
      setDetailRecord(null);
      setError(extractApiError(requestError));
    }
  };

  const { pageNumber, pageCount, firstItem, lastItem, hasPrevious, hasNext } =
    getPaginationState({ skip, total, limit });
  const listState = getListState({ loading, error, items: records });
  const hasActiveFilters =
    Boolean(appliedSearch) ||
    Object.values(filterValues).some((value) => value !== "");

  const submitSearch = (event) => {
    event.preventDefault();
    setAppliedSearch(searchInput.trim());
    setSkip(0);
  };

  const clearFilters = () => {
    setSearchInput("");
    setAppliedSearch("");
    setFilterValues(Object.fromEntries(filters.map((filter) => [filter.name, ""])));
    setSkip(0);
  };

  return (
    <section className="space-y-6">
      <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-end">
        <div>
          <p className="text-sm font-medium text-indigo-700">Business records</p>
          <h2 className="mt-1 text-2xl font-bold tracking-tight text-slate-950">
            {title}
          </h2>
          <p className="mt-1 text-sm text-slate-500">{description}</p>
        </div>
        {canManageOperations && (
          <button
            type="button"
            onClick={openCreate}
            className="inline-flex items-center justify-center gap-2 rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700"
          >
            <Plus className="h-4 w-4" />
            {createLabel}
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
      <ErrorAlert message={error} onRetry={loadRecords} />

      <form
        className="flex flex-col gap-3 rounded-2xl border border-slate-200 bg-white p-4 sm:flex-row sm:items-end"
        onSubmit={submitSearch}
      >
        <label className="min-w-0 flex-1 text-sm font-medium text-slate-700">
          Search
          <input
            type="search"
            value={searchInput}
            onChange={(event) => setSearchInput(event.target.value)}
            placeholder={searchPlaceholder}
            maxLength={100}
            className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
          />
        </label>
        {filters.map((filter) => (
          <label
            key={filter.name}
            className="text-sm font-medium text-slate-700 sm:min-w-40"
          >
            {filter.label}
            <select
              value={filterValues[filter.name] || ""}
              onChange={(event) => {
                setFilterValues((current) => ({
                  ...current,
                  [filter.name]: event.target.value,
                }));
                setSkip(0);
              }}
              className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
            >
              <option value="">All</option>
              {filter.options.map((option) => (
                <option key={option.value} value={option.value}>
                  {option.label}
                </option>
              ))}
            </select>
          </label>
        ))}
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
          <LoadingState message={`Loading ${title.toLowerCase()}...`} />
        ) : listState === "error" ? (
          <div className="px-6 py-10 text-center text-sm text-slate-500">
            {title} could not be loaded. Use Retry to try again.
          </div>
        ) : listState === "empty" ? (
          <div className="px-6 py-14 text-center">
            <Search className="mx-auto h-8 w-8 text-slate-300" />
            <h3 className="mt-3 font-semibold text-slate-800">
              No {title.toLowerCase()} found
            </h3>
            <p className="mt-1 text-sm text-slate-500">
              {hasActiveFilters
                ? "Try changing or clearing the search and filters."
                : "Create a record to get started."}
            </p>
          </div>
        ) : (
          <>
            <div className="overflow-x-auto">
              <table className="w-full min-w-[640px] text-left text-sm">
                <thead className="bg-slate-50 text-xs uppercase tracking-wide text-slate-500">
                  <tr>
                    {columns.map((column) => (
                      <th key={column.name} className="px-5 py-3 font-semibold">
                        {column.label}
                      </th>
                    ))}
                    <th className="px-5 py-3 text-right font-semibold">Actions</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {records.map((record) => (
                    <tr key={record.id} className="hover:bg-slate-50/70">
                      {columns.map((column) => {
                        const field = fields.find(
                          (candidate) => candidate.name === column.name
                        );
                        return (
                          <td key={column.name} className="px-5 py-3.5 text-slate-700">
                            {displayValue(record[column.name], field)}
                          </td>
                        );
                      })}
                      <td className="px-5 py-3.5">
                        <div className="flex justify-end gap-2">
                          <button
                            type="button"
                            onClick={() => showDetails(record)}
                            className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-indigo-700 hover:bg-indigo-50"
                          >
                            View
                          </button>
                          {canManageOperations && (
                            <>
                              <button
                                type="button"
                                onClick={() => openEdit(record)}
                                className="rounded-lg px-2.5 py-1.5 text-xs font-semibold text-slate-700 hover:bg-slate-100"
                              >
                                Edit
                              </button>
                              <button
                                type="button"
                                onClick={() => handleDelete(record)}
                                disabled={deletingId === record.id}
                                aria-label={`Delete ${resourceName.toLowerCase()} ${record.id}`}
                                className="rounded-lg p-1.5 text-rose-600 hover:bg-rose-50 disabled:opacity-50"
                              >
                                <Trash2 className="h-4 w-4" />
                              </button>
                            </>
                          )}
                        </div>
                      </td>
                    </tr>
                  ))}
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
                  className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Previous
                </button>
                <span className="px-1">
                  Page {pageNumber} of {pageCount}
                </span>
                <button
                  type="button"
                  disabled={!hasNext}
                  onClick={() => setSkip((current) => current + limit)}
                  className="rounded-lg border border-slate-200 px-3 py-1.5 font-medium text-slate-700 hover:bg-slate-50 disabled:cursor-not-allowed disabled:opacity-40"
                >
                  Next
                </button>
              </div>
            </div>
          </>
        )}
      </div>

      <Modal
        isOpen={Boolean(modalMode)}
        title={`${modalMode === "create" ? "Create" : "Edit"} ${resourceName}`}
        onClose={closeForm}
      >
        <form className="space-y-4" onSubmit={handleSubmit}>
          <ErrorAlert message={error} />
          {fields.map((field) => (
            <label
              key={field.name}
              className="block text-sm font-medium text-slate-700"
            >
              {field.label}
              {field.type === "textarea" ? (
                <textarea
                  required={field.required}
                  maxLength={field.maxLength}
                  rows={3}
                  value={formValues[field.name] ?? ""}
                  onChange={(event) =>
                    setFormValues((current) => ({
                      ...current,
                      [field.name]: event.target.value,
                    }))
                  }
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
              ) : field.type === "select" ? (
                <select
                  required={field.required}
                  value={formValues[field.name] ?? ""}
                  onChange={(event) =>
                    setFormValues((current) => ({
                      ...current,
                      [field.name]: event.target.value,
                    }))
                  }
                  className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                >
                  {field.options.map((option) => (
                    <option key={option.value} value={option.value}>
                      {option.label}
                    </option>
                  ))}
                </select>
              ) : (
                <input
                  type={field.type || "text"}
                  required={field.required}
                  maxLength={field.maxLength}
                  min={field.min}
                  step={field.step}
                  value={formValues[field.name] ?? ""}
                  onChange={(event) =>
                    setFormValues((current) => ({
                      ...current,
                      [field.name]: event.target.value,
                    }))
                  }
                  className="mt-1.5 w-full rounded-xl border border-slate-300 px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
                />
              )}
            </label>
          ))}
          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={closeForm}
              disabled={submitting}
              className="rounded-xl border border-slate-200 px-4 py-2.5 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={submitting}
              className="rounded-xl bg-indigo-600 px-4 py-2.5 text-sm font-semibold text-white hover:bg-indigo-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {submitting ? "Saving..." : "Save"}
            </button>
          </div>
        </form>
      </Modal>

      <Modal
        isOpen={Boolean(detailRecord)}
        title={`${resourceName} details`}
        onClose={() => setDetailRecord(null)}
      >
        {detailRecord?.loading ? (
          <LoadingState message="Loading record details..." />
        ) : detailRecord ? (
          <dl className="grid gap-4 sm:grid-cols-2">
            {fields.map((field) => (
              <div key={field.name}>
                <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                  {field.label}
                </dt>
                <dd className="mt-1 break-words text-sm text-slate-900">
                  {displayValue(detailRecord[field.name], field)}
                </dd>
              </div>
            ))}
            <div>
              <dt className="text-xs font-semibold uppercase tracking-wide text-slate-500">
                Record ID
              </dt>
              <dd className="mt-1 text-sm text-slate-900">{detailRecord.id}</dd>
            </div>
          </dl>
        ) : null}
      </Modal>
    </section>
  );
}
