import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ProtectedRoute, RoleRoute } from "../auth/ProtectedRoute";
import Layout from "../components/Layout";
import { page, signIn } from "../test/helpers";
import { apiError, renderAt } from "../test/utils";
import AdminAudit from "./AdminAudit";
import AdminRules from "./AdminRules";
import AdminUsers from "./AdminUsers";
import ImportInvoices from "./ImportInvoices";

const app = (route) =>
  renderAt(
    <Routes>
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route element={<RoleRoute roles={["ADMIN", "AP_CLERK"]} />}><Route path="/import" element={<ImportInvoices />} /></Route>
          <Route element={<RoleRoute roles={["ADMIN"]} />}>
            <Route path="/admin/users" element={<AdminUsers />} />
            <Route path="/admin/rules" element={<AdminRules />} />
            <Route path="/admin/audit" element={<AdminAudit />} />
          </Route>
        </Route>
      </Route>
    </Routes>,
    { route }
  );

const USERS = [
  { id: 1, email: "admin@x.com", full_name: "Admin A", role: "ADMIN", is_active: true, date_joined: "2026-01-01T00:00:00Z" },
  { id: 2, email: "vic@x.com", full_name: "Vic V", role: "VIEWER", is_active: true, date_joined: "2026-02-01T00:00:00Z" },
];

beforeEach(() => vi.restoreAllMocks());

describe("Admin menu and access", () => {
  it("shows admin links only to admins and blocks others", async () => {
    signIn("AP_CLERK", {});
    app("/admin/users");
    expect(await screen.findByText("Not authorized")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "Users" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Import invoices" })).toBeInTheDocument();
  });
});

describe("Users and roles", () => {
  it("promotes a user and only enables Save once something changed", async () => {
    signIn("ADMIN", { "/users/": USERS });
    const patch = vi.spyOn(api, "patch").mockResolvedValue({ data: {} });
    app("/admin/users");
    const save = (await screen.findAllByRole("button", { name: "Save" }))[1];
    expect(save).toBeDisabled();
    await userEvent.selectOptions(screen.getByLabelText("Role for vic@x.com"), "APPROVER");
    expect(save).toBeEnabled();
    await userEvent.click(save);
    await waitFor(() => expect(patch).toHaveBeenCalledWith("/users/2/role/", { role: "APPROVER", is_active: true }));
    expect(await screen.findByRole("status")).toHaveTextContent("Updated vic@x.com.");
  });

  it("shows the server's protection against demoting the last admin", async () => {
    signIn("ADMIN", { "/users/": USERS });
    vi.spyOn(api, "patch").mockRejectedValue(apiError(409, { code: "conflict", message: "Cannot demote or deactivate the last active administrator.", details: {} }));
    app("/admin/users");
    await userEvent.selectOptions(await screen.findByLabelText("Role for admin@x.com"), "VIEWER");
    await userEvent.click(screen.getAllByRole("button", { name: "Save" })[0]);
    expect(await screen.findByRole("alert")).toHaveTextContent("last active administrator");
    expect(screen.getByLabelText("Role for admin@x.com")).toHaveValue("ADMIN"); // reverted
    expect(screen.getByText("(you)")).toBeInTheDocument();
  });

  it("can deactivate an account", async () => {
    signIn("ADMIN", { "/users/": USERS });
    const patch = vi.spyOn(api, "patch").mockResolvedValue({ data: {} });
    app("/admin/users");
    await userEvent.click(await screen.findByLabelText("Active vic@x.com"));
    await userEvent.click(screen.getAllByRole("button", { name: "Save" })[1]);
    await waitFor(() => expect(patch).toHaveBeenCalledWith("/users/2/role/", { role: "VIEWER", is_active: false }));
  });
});

describe("Rules", () => {
  const RULES = { quantity_tolerance_pct: "2.00", price_tolerance_pct: "1.00", second_approval_threshold: "50000.00" };

  it("loads current values and saves changes", async () => {
    signIn("ADMIN", { "/matching-rules/": RULES });
    const patch = vi.spyOn(api, "patch").mockResolvedValue({ data: { ...RULES, price_tolerance_pct: "3" } });
    app("/admin/rules");
    const price = await screen.findByLabelText("Price tolerance (%)");
    expect(price).toHaveValue(1);
    await userEvent.clear(price);
    await userEvent.type(price, "3");
    await userEvent.click(screen.getByRole("button", { name: "Save rules" }));
    await waitFor(() => expect(patch).toHaveBeenCalledWith("/matching-rules/", { quantity_tolerance_pct: "2.00", price_tolerance_pct: "3", second_approval_threshold: "50000.00" }));
    expect(await screen.findByRole("status")).toHaveTextContent("Rules saved.");
  });

  it("shows field errors from the server", async () => {
    signIn("ADMIN", { "/matching-rules/": RULES });
    vi.spyOn(api, "patch").mockRejectedValue(apiError(400, { code: "validation_error", message: "Validation failed.", details: { price_tolerance_pct: ["Ensure this value is less than or equal to 100."] } }));
    app("/admin/rules");
    await userEvent.click(await screen.findByRole("button", { name: "Save rules" }));
    expect(await screen.findByText(/less than or equal to 100/)).toBeInTheDocument();
  });
});

describe("Audit log", () => {
  it("lists entries, links invoice events and filters by entity", async () => {
    const get = signIn("ADMIN", { "/audit-logs/": page([
      { id: 1, created_at: "2026-03-05T09:00:00Z", actor_email: "clerk@x.com", action: "invoice.matched", entity_type: "invoice", entity_id: 5, summary: "Invoice INV-1 matched: MATCHED" },
      { id: 2, created_at: "2026-03-05T08:00:00Z", actor_email: "admin@x.com", action: "user.role_changed", entity_type: "user", entity_id: 2, summary: "vic@x.com: VIEWER -> APPROVER" },
    ]) });
    app("/admin/audit");
    expect(await screen.findByRole("link", { name: /Invoice INV-1 matched/ })).toHaveAttribute("href", "/invoices/5");
    expect(screen.getByText("vic@x.com: VIEWER -> APPROVER").closest("a")).toBeNull();
    await userEvent.selectOptions(screen.getByLabelText("Entity filter"), "invoice");
    await waitFor(() => expect(get).toHaveBeenCalledWith("/audit-logs/", { params: { entity_type: "invoice", page: 1 } }));
  });
});

describe("Import invoices", () => {
  const csv = () => new File(["invoice_number\n"], "invoices.csv", { type: "text/csv" });

  it("uploads the file to the import service with auto-match and shows the per-invoice report", async () => {
    signIn("AP_CLERK", {});
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {
      total_invoices: 3, created: 2, failed: 1,
      results: [
        { invoice_number: "E2E-1", status: "created", invoice_id: 11, match_status: "MATCHED", errors: [] },
        { invoice_number: "E2E-2", status: "created", invoice_id: 12, match_status: "EXCEPTION", errors: [] },
        { invoice_number: "E2E-3", status: "failed", invoice_id: null, match_status: null, errors: ["Row 5: invoice_date: Input should be a valid date"] },
      ] } });
    app("/import");
    const button = await screen.findByRole("button", { name: "Import" });
    expect(button).toBeDisabled();
    await userEvent.upload(screen.getByLabelText("CSV file"), csv());
    await userEvent.click(button);
    expect(await screen.findByText(/2 of 3 invoice\(s\) created, 1 failed/)).toBeInTheDocument();
    const [url, body, config] = post.mock.calls[0];
    expect(url).toBe("/import-api/v1/imports/invoices");
    expect(body.get("file").name).toBe("invoices.csv");
    expect(config).toEqual({ baseURL: "", params: { auto_match: true } });
    expect(screen.getByRole("link", { name: "E2E-1" })).toHaveAttribute("href", "/invoices/11");
    expect(screen.getByText(/Row 5: invoice_date/)).toBeInTheDocument();
  });

  it("shows service errors such as a viewer being refused", async () => {
    signIn("ADMIN", {});
    vi.spyOn(api, "post").mockRejectedValue(apiError(400, { code: "validation_error", message: "Missing required column(s): quantity.", details: {} }));
    app("/import");
    await userEvent.upload(await screen.findByLabelText("CSV file"), csv());
    await userEvent.click(screen.getByRole("button", { name: "Import" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("Missing required column");
  });

  it("offers a downloadable template", async () => {
    signIn("ADMIN", {});
    app("/import");
    const link = await screen.findByRole("link", { name: "Download a template" });
    expect(decodeURIComponent(link.getAttribute("href"))).toContain("invoice_number,purchase_order_id");
    expect(link).toHaveAttribute("download", "invoice-import-template.csv");
  });
});
