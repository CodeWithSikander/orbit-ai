import { useEffect, useMemo, useState } from "react";
import { extractApiError } from "../api/client";
import { fetchListPage, getPaginationState } from "../api/listing";

export default function PagedSearchSelect({
  label,
  api,
  value,
  onChange,
  getOptionLabel,
  required = false,
}) {
  const [searchInput, setSearchInput] = useState("");
  const [appliedSearch, setAppliedSearch] = useState("");
  const [skip, setSkip] = useState(0);
  const [items, setItems] = useState([]);
  const [total, setTotal] = useState(0);
  const [selectedRecord, setSelectedRecord] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const limit = 10;

  useEffect(() => {
    let active = true;
    setLoading(true);
    setError("");
    fetchListPage(api, { skip, limit, search: appliedSearch })
      .then((result) => {
        if (!active) return;
        setItems(result.items);
        setTotal(result.total);
      })
      .catch((requestError) => {
        if (active) setError(extractApiError(requestError));
      })
      .finally(() => {
        if (active) setLoading(false);
      });
    return () => {
      active = false;
    };
  }, [api, appliedSearch, skip]);

  useEffect(() => {
    if (!value) {
      setSelectedRecord(null);
      return undefined;
    }
    const selectedFromPage = items.find((item) => item.id === Number(value));
    if (selectedFromPage) {
      setSelectedRecord(selectedFromPage);
      return undefined;
    }
    if (selectedRecord?.id === Number(value)) return undefined;

    let active = true;
    api
      .getById(value)
      .then((record) => {
        if (active) setSelectedRecord(record);
      })
      .catch((requestError) => {
        if (active) setError(extractApiError(requestError));
      });
    return () => {
      active = false;
    };
  }, [api, items, selectedRecord, value]);

  const { pageNumber, pageCount, hasPrevious, hasNext } = getPaginationState({
    skip,
    total,
    limit,
  });
  const visibleItems = useMemo(() => {
    if (
      selectedRecord &&
      String(selectedRecord.id) === String(value) &&
      !items.some((item) => item.id === selectedRecord.id)
    ) {
      return [selectedRecord, ...items];
    }
    return items;
  }, [items, selectedRecord, value]);

  const submitSearch = (event) => {
    event.preventDefault();
    setAppliedSearch(searchInput.trim());
    setSkip(0);
  };

  const clearSearch = () => {
    setSearchInput("");
    setAppliedSearch("");
    setSkip(0);
  };

  return (
    <div className="space-y-2">
      <label className="block text-sm font-medium text-slate-700">
        {label}
        <select
          required={required}
          value={value || ""}
          onChange={(event) => {
            const selected = items.find(
              (item) => String(item.id) === event.target.value
            );
            if (selected) setSelectedRecord(selected);
            onChange(event.target.value, selected || null);
          }}
          className="mt-1.5 w-full rounded-xl border border-slate-300 bg-white px-3 py-2.5 font-normal outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        >
          <option value="">Select {label.toLowerCase()}</option>
          {visibleItems.map((item) => (
            <option key={item.id} value={item.id}>
              {getOptionLabel(item)}
            </option>
          ))}
        </select>
      </label>
      <form className="flex gap-2" onSubmit={submitSearch}>
        <input
          type="search"
          value={searchInput}
          onChange={(event) => setSearchInput(event.target.value)}
          placeholder={`Search ${label.toLowerCase()}s`}
          maxLength={100}
          aria-label={`Search ${label.toLowerCase()}s`}
          className="min-w-0 flex-1 rounded-lg border border-slate-300 px-3 py-2 text-sm outline-none focus:border-indigo-500 focus:ring-2 focus:ring-indigo-100"
        />
        <button
          type="submit"
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50"
        >
          Search
        </button>
        <button
          type="button"
          onClick={clearSearch}
          disabled={!searchInput && !appliedSearch}
          className="rounded-lg border border-slate-200 px-3 py-2 text-sm font-semibold text-slate-700 hover:bg-slate-50 disabled:opacity-50"
        >
          Clear
        </button>
      </form>
      <div className="flex items-center justify-between gap-3 text-xs text-slate-500">
        <span aria-live="polite">
          {loading
            ? "Loading options..."
            : error
              ? "Options unavailable."
              : total === 0
                ? "No matching records."
                : `${total} record(s) found`}
        </span>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={loading || !hasPrevious}
            onClick={() => setSkip((current) => Math.max(0, current - limit))}
            className="rounded border border-slate-200 px-2 py-1 disabled:opacity-40"
          >
            Previous
          </button>
          <span>
            Page {pageNumber} of {pageCount}
          </span>
          <button
            type="button"
            disabled={loading || !hasNext}
            onClick={() => setSkip((current) => current + limit)}
            className="rounded border border-slate-200 px-2 py-1 disabled:opacity-40"
          >
            Next
          </button>
        </div>
      </div>
      {error && <p role="alert" className="text-sm text-rose-700">{error}</p>}
    </div>
  );
}
