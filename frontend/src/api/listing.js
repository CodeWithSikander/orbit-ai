export function buildListQuery({ skip, limit, search, filters = {} }) {
  const query = { skip, limit };
  const normalizedSearch = search?.trim();
  if (normalizedSearch) query.search = normalizedSearch;
  for (const [key, value] of Object.entries(filters)) {
    if (value !== undefined && value !== null && value !== "") {
      query[key] = value;
    }
  }
  return query;
}

export function getListState({ loading, error, items }) {
  if (loading) return "loading";
  if (error && items.length === 0) return "error";
  if (items.length === 0) return "empty";
  return "ready";
}

export function getPaginationState({ skip, total, limit }) {
  return {
    pageNumber: Math.floor(skip / limit) + 1,
    pageCount: Math.max(1, Math.ceil(total / limit)),
    firstItem: total === 0 ? 0 : skip + 1,
    lastItem: Math.min(skip + limit, total),
    hasPrevious: skip > 0,
    hasNext: skip + limit < total,
  };
}

export function fetchListPage(api, { skip, limit, search }) {
  return api.list(buildListQuery({ skip, limit, search }));
}
