import { vi } from "vitest";
import { api, tokenStore } from "../api/client";

/** Pretend to be signed in as a given role. `routes` maps GET urls to response data. */
export function signIn(role, routes = {}) {
  tokenStore.set({ access: "A", refresh: "R" });
  const user = { id: 1, email: `${role.toLowerCase()}@x.com`, first_name: "Test", last_name: "User", phone: "", role, date_joined: "2026-01-01T00:00:00Z" };
  return vi.spyOn(api, "get").mockImplementation(async (url, config) => {
    if (url === "/auth/me/") return { data: user };
    const handler = routes[url];
    if (handler === undefined) throw new Error(`Unmocked GET ${url}`);
    return { data: typeof handler === "function" ? handler(config) : handler };
  });
}

export const page = (results) => ({ count: results.length, next: null, previous: null, results });
