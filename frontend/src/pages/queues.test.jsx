import { screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { ProtectedRoute, RoleRoute } from "../auth/ProtectedRoute";
import Layout from "../components/Layout";
import { page, signIn } from "../test/helpers";
import { renderAt } from "../test/utils";
import Approvals from "./Approvals";
import Exceptions from "./Exceptions";

const EXC = { id: 1, invoice: 5, code: "PRICE_VARIANCE", message: "Line 1: unit price 60 differs", status: "OPEN", created_at: "2026-03-05T09:00:00Z" };
const ITEM = { id: 3, invoice: 5, invoice_number: "INV-1001", vendor_name: "Acme", total_amount: "20750.00", invoice_date: "2026-03-05", level: 1 };

const app = (route) =>
  renderAt(
    <Routes>
      <Route element={<ProtectedRoute />}>
        <Route element={<Layout />}>
          <Route path="/exceptions" element={<Exceptions />} />
          <Route element={<RoleRoute roles={["APPROVER", "ADMIN"]} />}><Route path="/approvals" element={<Approvals />} /></Route>
        </Route>
      </Route>
    </Routes>,
    { route }
  );

beforeEach(() => vi.restoreAllMocks());

describe("Exception queue", () => {
  it("lists open exceptions with a link to review the invoice, and filters by status", async () => {
    const get = signIn("VIEWER", { "/match-exceptions/": page([EXC]) });
    app("/exceptions");
    expect(await screen.findByRole("link", { name: "Review invoice" })).toHaveAttribute("href", "/invoices/5");
    expect(get).toHaveBeenCalledWith("/match-exceptions/", { params: { status: "OPEN", page: 1 } });
    await userEvent.selectOptions(screen.getByLabelText("Issue filter"), "NOT_RECEIVED");
    await vi.waitFor(() => expect(get).toHaveBeenCalledWith("/match-exceptions/", { params: { status: "OPEN", code: "NOT_RECEIVED", page: 1 } }));
  });

  it("says so when there is nothing to review", async () => {
    signIn("AP_CLERK", { "/match-exceptions/": page([]) });
    app("/exceptions");
    expect(await screen.findByText("No exceptions found.")).toBeInTheDocument();
  });
});

describe("Approval queue", () => {
  it("shows what is waiting for the approver", async () => {
    signIn("APPROVER", { "/approvals/queue/": [ITEM] });
    app("/approvals");
    expect(await screen.findByText("INV-1001")).toBeInTheDocument();
    expect(screen.getByText("Level 1")).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Review" })).toHaveAttribute("href", "/invoices/5");
  });

  it("shows an empty state", async () => {
    signIn("ADMIN", { "/approvals/queue/": [] });
    app("/approvals");
    expect(await screen.findByText("Nothing is waiting for you.")).toBeInTheDocument();
  });

  it("is hidden from clerks in the menu and blocked if they open the URL", async () => {
    signIn("AP_CLERK", {});
    app("/approvals");
    expect(await screen.findByText("Not authorized")).toBeInTheDocument();
    expect(screen.queryByRole("link", { name: "My approvals" })).not.toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Exceptions" })).toBeInTheDocument();
  });

  it("appears in the menu for approvers", async () => {
    signIn("APPROVER", { "/approvals/queue/": [] });
    app("/approvals");
    expect(await screen.findByRole("link", { name: "My approvals" })).toBeInTheDocument();
  });
});
