import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../api/client";

export const PAGE_SIZE = 20;

/** Loads a paginated list endpoint. Changing the filters sends the user back to page 1. */
export function usePaginated(path, params = {}) {
  const key = JSON.stringify(params);
  const [page, setPage] = useState(1);
  const [state, setState] = useState({ items: [], count: 0, loading: true, error: "" });

  useEffect(() => setPage(1), [key]);

  const load = useCallback(() => {
    setState((s) => ({ ...s, loading: true, error: "" }));
    const query = Object.fromEntries(Object.entries({ ...JSON.parse(key), page }).filter(([, v]) => v !== "" && v != null));
    return api
      .get(path, { params: query })
      .then(({ data }) => setState({ items: data.results, count: data.count, loading: false, error: "" }))
      .catch((e) => setState({ items: [], count: 0, loading: false, error: errorMessage(e) }));
  }, [path, key, page]);

  useEffect(() => { load(); }, [load]);

  return { ...state, page, setPage, totalPages: Math.max(1, Math.ceil(state.count / PAGE_SIZE)), reload: load };
}
