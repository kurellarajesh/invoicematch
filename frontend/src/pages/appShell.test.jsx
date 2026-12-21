import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api, tokenStore } from "../api/client";
import { ProtectedRoute } from "../auth/ProtectedRoute";
import Layout from "../components/Layout";
import { apiError, renderAt } from "../test/utils";
import Dashboard from "./Dashboard";
import Profile from "./Profile";

const USER = { email: "pat@x.com", first_name: "Pat", last_name: "Lee", phone: "", role: "AP_CLERK", date_joined: "2026-01-01T00:00:00Z" };
const SUMMARY = {
  invoices: { total: 3, by_status: { MATCHED: 2, EXCEPTION: 1 }, amount_by_status: { MATCHED: "1500.00", EXCEPTION: "200.50" } },
  exceptions: { open: 1, by_code: { PRICE_VARIANCE: 1 } },
  purchase_orders: { by_status: { ISSUED: 4 } },
  vendors: { active: 2 },
  approvals: { awaiting_me: 5 },
  top_vendors: [{ vendor: "Acme Supplies", amount: "1500.00" }],
  recent_activity: [{ id: 1, actor_email: "pat@x.com", summary: "Invoice INV-1 matched", created_at: "2026-02-01T10:00:00Z" }],
};

function app(route) {
  tokenStore.set({ access: "A", refresh: "R" });
  return renderAt(
    <Routes>
      <Route path="/login" element={<p>login page</p>} />
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/" element={<Dashboard />} />
          <Route path="/profile" element={<Profile />} />
        </Route>
      </Route>
    </Routes>,
    { route }
  );
}

beforeEach(() => vi.restoreAllMocks());

describe("Dashboard inside the layout", () => {
  it("shows the numbers from the API and the signed-in user", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url) => ({ data: url === "/auth/me/" ? USER : SUMMARY }));
    app("/");
    expect(await screen.findByText("Welcome, Pat")).toBeInTheDocument();
    expect(screen.getByText("Awaiting my approval").previousSibling).toHaveTextContent("5");
    expect(screen.getByText("Acme Supplies")).toBeInTheDocument();
    expect(screen.getByText("Invoice INV-1 matched")).toBeInTheDocument();
    expect(screen.getAllByText("₹1,500.00", { selector: "td" })).toHaveLength(2); // status table + top vendors
    expect(screen.getByRole("navigation", { name: "Main" })).toHaveTextContent("AP_CLERK");
  });

  it("shows an error when the dashboard cannot load", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url) => {
      if (url === "/auth/me/") return { data: USER };
      throw apiError(500, { code: "server_error", message: "An unexpected error occurred.", details: {} });
    });
    app("/");
    expect(await screen.findByRole("alert")).toHaveTextContent("unexpected error");
  });

  it("signs out from the sidebar", async () => {
    vi.spyOn(api, "get").mockImplementation(async (url) => ({ data: url === "/auth/me/" ? USER : SUMMARY }));
    const post = vi.spyOn(api, "post").mockResolvedValue({});
    app("/");
    await userEvent.click(await screen.findByRole("button", { name: "Sign out" }));
    expect(await screen.findByText("login page")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/auth/logout/", { refresh: "R" });
  });
});

describe("Profile", () => {
  beforeEach(() => vi.spyOn(api, "get").mockResolvedValue({ data: USER }));

  it("updates only the editable fields and confirms", async () => {
    const patch = vi.spyOn(api, "patch").mockResolvedValue({ data: {} });
    app("/profile");
    const phone = await screen.findByLabelText("Phone");
    await userEvent.type(phone, "9999999999");
    await userEvent.click(screen.getByRole("button", { name: "Save profile" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Profile updated.");
    expect(patch).toHaveBeenCalledWith("/auth/me/", { first_name: "Pat", last_name: "Lee", phone: "9999999999" });
    expect(screen.getByLabelText("Email")).toHaveAttribute("readonly");
    expect(screen.getByLabelText("Role")).toHaveAttribute("readonly");
  });

  it("changes the password and sends the user back to sign in", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({});
    app("/profile");
    await userEvent.type(await screen.findByLabelText("Current password"), "Old-Pass!1234");
    await userEvent.type(screen.getByLabelText("New password"), "Brand-New-Pass#77");
    await userEvent.type(screen.getByLabelText("Confirm new password"), "Brand-New-Pass#77");
    await userEvent.click(screen.getByRole("button", { name: "Change password" }));
    expect(await screen.findByText("login page")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/auth/change-password/", { current_password: "Old-Pass!1234", new_password: "Brand-New-Pass#77" });
    expect(tokenStore.get()).toBeNull();
  });

  it("shows the server's message for a wrong current password", async () => {
    vi.spyOn(api, "post").mockRejectedValue(apiError(400, { code: "validation_error", message: "Validation failed.", details: { current_password: ["Current password is incorrect."] } }));
    app("/profile");
    await userEvent.type(await screen.findByLabelText("Current password"), "nope");
    await userEvent.type(screen.getByLabelText("New password"), "Brand-New-Pass#77");
    await userEvent.type(screen.getByLabelText("Confirm new password"), "Brand-New-Pass#77");
    await userEvent.click(screen.getByRole("button", { name: "Change password" }));
    await waitFor(() => expect(screen.getByText("Current password is incorrect.")).toBeInTheDocument());
  });

  it("rejects mismatched new passwords locally", async () => {
    const post = vi.spyOn(api, "post");
    app("/profile");
    await userEvent.type(await screen.findByLabelText("Current password"), "x");
    await userEvent.type(screen.getByLabelText("New password"), "Brand-New-Pass#77");
    await userEvent.type(screen.getByLabelText("Confirm new password"), "different");
    await userEvent.click(screen.getByRole("button", { name: "Change password" }));
    expect(await screen.findByText("Passwords do not match.")).toBeInTheDocument();
    expect(post).not.toHaveBeenCalled();
  });
});
