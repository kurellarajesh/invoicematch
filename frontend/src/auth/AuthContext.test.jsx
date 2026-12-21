import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, tokenStore } from "../api/client";
import { AuthProvider, useAuth } from "./AuthContext";

function Probe() {
  const { user, loading, login, logout, hasRole } = useAuth();
  if (loading) return <p>loading</p>;
  return (
    <div>
      <p>user: {user ? user.email : "none"}</p>
      <p>admin: {String(hasRole("ADMIN"))}</p>
      <button onClick={() => login("a@x.com", "pw")}>login</button>
      <button onClick={logout}>logout</button>
    </div>
  );
}

const renderProbe = () => render(<AuthProvider><Probe /></AuthProvider>);

describe("AuthProvider", () => {
  beforeEach(() => vi.restoreAllMocks());

  it("starts logged out when there are no stored tokens", () => {
    renderProbe();
    expect(screen.getByText("user: none")).toBeInTheDocument();
  });

  it("logs in, stores the tokens and exposes the user and role helper", async () => {
    vi.spyOn(api, "post").mockResolvedValue({ data: { access: "A", refresh: "R", user: { email: "a@x.com", role: "ADMIN" } } });
    renderProbe();
    await userEvent.click(screen.getByText("login"));
    expect(await screen.findByText("user: a@x.com")).toBeInTheDocument();
    expect(screen.getByText("admin: true")).toBeInTheDocument();
    expect(tokenStore.get()).toEqual({ access: "A", refresh: "R" });
  });

  it("restores the session from stored tokens", async () => {
    tokenStore.set({ access: "A", refresh: "R" });
    vi.spyOn(api, "get").mockResolvedValue({ data: { email: "back@x.com", role: "VIEWER" } });
    renderProbe();
    expect(await screen.findByText("user: back@x.com")).toBeInTheDocument();
    expect(screen.getByText("admin: false")).toBeInTheDocument();
  });

  it("drops invalid stored tokens", async () => {
    tokenStore.set({ access: "bad", refresh: "bad" });
    vi.spyOn(api, "get").mockRejectedValue(new Error("401"));
    renderProbe();
    expect(await screen.findByText("user: none")).toBeInTheDocument();
    expect(tokenStore.get()).toBeNull();
  });

  it("logout blacklists the refresh token and clears the session even if the call fails", async () => {
    tokenStore.set({ access: "A", refresh: "R" });
    vi.spyOn(api, "get").mockResolvedValue({ data: { email: "a@x.com", role: "VIEWER" } });
    const post = vi.spyOn(api, "post").mockRejectedValue(new Error("network"));
    renderProbe();
    await screen.findByText("user: a@x.com");
    await userEvent.click(screen.getByText("logout"));
    await waitFor(() => expect(screen.getByText("user: none")).toBeInTheDocument());
    expect(post).toHaveBeenCalledWith("/auth/logout/", { refresh: "R" });
    expect(tokenStore.get()).toBeNull();
  });
});
