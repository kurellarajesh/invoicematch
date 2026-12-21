import axios from "axios";

const API_URL = import.meta.env.VITE_API_URL || "/api/v1";
export const IMPORT_URL = import.meta.env.VITE_IMPORT_URL || "/import-api";

const STORAGE_KEY = "im_tokens";

export const tokenStore = {
  get() {
    try {
      return JSON.parse(localStorage.getItem(STORAGE_KEY)) || null;
    } catch {
      return null;
    }
  },
  set(tokens) {
    localStorage.setItem(STORAGE_KEY, JSON.stringify(tokens));
  },
  clear() {
    localStorage.removeItem(STORAGE_KEY);
  },
};

export const api = axios.create({ baseURL: API_URL });

// Attach the access token to every request.
api.interceptors.request.use((config) => {
  const tokens = tokenStore.get();
  if (tokens?.access) config.headers.Authorization = `Bearer ${tokens.access}`;
  return config;
});

// When the short-lived access token expires, refresh it once and replay the request.
// All requests that fail at the same moment share one refresh call (single flight).
let refreshing = null;

async function refreshAccessToken() {
  const tokens = tokenStore.get();
  if (!tokens?.refresh) throw new Error("No refresh token");
  const { data } = await axios.post(`${API_URL}/auth/refresh/`, { refresh: tokens.refresh });
  // Django rotates the refresh token, so the new one must replace the old.
  tokenStore.set({ access: data.access, refresh: data.refresh || tokens.refresh });
  return data.access;
}

api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const original = error.config;
    const isAuthCall = original?.url?.includes("/auth/login/") || original?.url?.includes("/auth/refresh/");
    if (error.response?.status === 401 && original && !original._retried && !isAuthCall && tokenStore.get()?.refresh) {
      original._retried = true;
      try {
        refreshing = refreshing || refreshAccessToken().finally(() => (refreshing = null));
        const access = await refreshing;
        original.headers.Authorization = `Bearer ${access}`;
        return api(original);
      } catch {
        tokenStore.clear();
        window.dispatchEvent(new Event("im:logout"));
      }
    }
    return Promise.reject(error);
  }
);

/** Turns any API error into one readable sentence. */
export function errorMessage(error) {
  const body = error?.response?.data?.error;
  if (!body) {
    if (error?.response) return `Request failed (HTTP ${error.response.status}).`;
    return "Cannot reach the server. Please try again.";
  }
  const details = body.details;
  if (details && typeof details === "object" && Object.keys(details).length) {
    const flat = Object.entries(details)
      .map(([field, value]) => `${field}: ${Array.isArray(value) ? value.join(" ") : JSON.stringify(value)}`)
      .join(" | ");
    return `${body.message} ${flat}`;
  }
  return body.message || "Something went wrong.";
}

/** Field-level errors from a validation response, e.g. {email: "Enter a valid email."}. */
export function fieldErrors(error) {
  const details = error?.response?.data?.error?.details;
  if (!details || typeof details !== "object") return {};
  return Object.fromEntries(
    Object.entries(details).map(([field, value]) => [field, Array.isArray(value) ? value.join(" ") : String(value)])
  );
}
