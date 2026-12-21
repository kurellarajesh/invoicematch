import { screen } from "@testing-library/react";
import { Route, Routes } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { api, tokenStore } from "../api/client";
import { renderAt } from "../test/utils";
import { ProtectedRoute, RoleRoute } from "./ProtectedRoute";

const tree = (
  <Routes>
    <Route path="/login" element={<p>login page</p>} />
    <Route element={<ProtectedRoute />}>
      <Route path="/secret" element={<p>secret page</p>} />
      <Route element={<RoleRoute roles={["ADMIN"]} />}>
        <Route path="/admin" element={<p>admin page</p>} />
      </Route>
    </Route>
  </Routes>
);

function signInAs(role) {
  tokenStore.set({ access: "A", refresh: "R" });
  vi.spyOn(api, "get").mockResolvedValue({ data: { email: "u@x.com", first_name: "U", role } });
}

describe("route guards", () => {
  it("redirects anonymous visitors to the login page", async () => {
    renderAt(tree, { route: "/secret" });
    expect(await screen.findByText("login page")).toBeInTheDocument();
  });

  it("lets signed-in users through", async () => {
    signInAs("VIEWER");
    renderAt(tree, { route: "/secret" });
    expect(await screen.findByText("secret page")).toBeInTheDocument();
  });

  it("blocks a role that is not allowed", async () => {
    signInAs("VIEWER");
    renderAt(tree, { route: "/admin" });
    expect(await screen.findByText("Not authorized")).toBeInTheDocument();
    expect(screen.queryByText("admin page")).not.toBeInTheDocument();
  });

  it("allows the permitted role", async () => {
    signInAs("ADMIN");
    renderAt(tree, { route: "/admin" });
    expect(await screen.findByText("admin page")).toBeInTheDocument();
  });
});
