import { screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ProtectedRoute } from "../auth/ProtectedRoute";
import { page, signIn } from "../test/helpers";
import { apiError, renderAt } from "../test/utils";
import InvoiceDetail from "./InvoiceDetail";
import InvoiceNew from "./InvoiceNew";
import Invoices from "./Invoices";

const INVOICE = {
  id: 5, invoice_number: "INV-1001", vendor_name: "Acme Supplies", po_number: "PO-2026-00007", purchase_order: 7, status: "SUBMITTED",
  invoice_date: "2026-03-05", due_date: "2026-04-04", currency: "INR", tax_amount: "0.00", subtotal: "5550.00", total_amount: "5550.00",
  rejection_reason: "", lines: [{ id: 1, line_number: 1, description: "Steel rods", quantity: "100.000", unit_price: "55.50", line_total: "5550.00" }],
};
const EXC = { id: 21, code: "PRICE_VARIANCE", message: "Line 1: unit price 60 differs from PO price 55.5", expected: "55.5", actual: "60", status: "OPEN", resolution_note: "" };

function detail(role, { invoice = INVOICE, exceptions = [], approvals = [], history = [] } = {}) {
  signIn(role, {
    "/invoices/5/": invoice, "/match-exceptions/": page(exceptions),
    "/invoices/5/approvals/": approvals, "/invoices/5/history/": history,
  });
  return renderAt(
    <Routes><Route element={<ProtectedRoute />}><Route path="/invoices/:id" element={<InvoiceDetail />} /></Route></Routes>,
    { route: "/invoices/5" }
  );
}
const buttons = () => screen.queryAllByRole("button").map((b) => b.textContent);

beforeEach(() => vi.restoreAllMocks());

describe("Invoice list", () => {
  it("shows invoices with status and links, and the submit button only for clerks", async () => {
    signIn("AP_CLERK", { "/invoices/": page([INVOICE]) });
    renderAt(<Routes><Route element={<ProtectedRoute />}><Route path="/invoices" element={<Invoices />} /></Route></Routes>, { route: "/invoices" });
    expect(await screen.findByRole("link", { name: "INV-1001" })).toHaveAttribute("href", "/invoices/5");
    expect(screen.getByText("Submitted", { selector: ".badge" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Submit invoice" })).toBeInTheDocument();
  });
});

describe("Submit invoice", () => {
  const PO_LIST = { id: 7, po_number: "PO-2026-00007", vendor_name: "Acme Supplies", status: "FULLY_RECEIVED" };
  const PO_DETAIL = { id: 7, lines: [
    { id: 11, line_number: 1, description: "Steel", quantity: "100.000", received_quantity: "100.000", unit_price: "55.50" },
    { id: 12, line_number: 2, description: "Cement", quantity: "40.000", received_quantity: "40.000", unit_price: "380.00" },
  ] };

  it("lists only billable POs and posts just the lines that have a billed quantity", async () => {
    signIn("AP_CLERK", {
      "/purchase-orders/": page([PO_LIST, { ...PO_LIST, id: 8, po_number: "PO-DRAFT", status: "DRAFT" }]),
      "/purchase-orders/7/": PO_DETAIL,
    });
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: { id: 5 } });
    renderAt(
      <Routes><Route element={<ProtectedRoute />}>
        <Route path="/invoices/new" element={<InvoiceNew />} /><Route path="/invoices/:id" element={<p>detail page</p>} />
      </Route></Routes>,
      { route: "/invoices/new" }
    );
    await screen.findByRole("option", { name: /PO-2026-00007/ });
    expect(screen.queryByRole("option", { name: /PO-DRAFT/ })).not.toBeInTheDocument();
    await userEvent.type(screen.getByLabelText("Invoice number"), "INV-1001");
    await userEvent.selectOptions(screen.getByLabelText("Purchase order"), "7");
    expect(await screen.findByLabelText("Billed price line 1")).toHaveValue(55.5); // prefilled from the PO
    await userEvent.type(screen.getByLabelText("Billed quantity line 1"), "100");
    await userEvent.click(screen.getByRole("button", { name: "Submit invoice" }));
    expect(await screen.findByText("detail page")).toBeInTheDocument();
    const payload = post.mock.calls[0][1];
    expect(payload).toMatchObject({ invoice_number: "INV-1001", purchase_order: 7, tax_amount: "0" });
    expect(payload.lines).toEqual([{ po_line: 11, quantity: "100", unit_price: "55.50" }]);
  });

  it("requires at least one billed line and surfaces duplicate-invoice errors", async () => {
    signIn("AP_CLERK", { "/purchase-orders/": page([PO_LIST]), "/purchase-orders/7/": PO_DETAIL });
    const post = vi.spyOn(api, "post").mockRejectedValue(apiError(409, { code: "conflict", message: "Invoice INV-1001 from Acme Supplies has already been submitted.", details: {} }));
    renderAt(<Routes><Route element={<ProtectedRoute />}><Route path="/invoices/new" element={<InvoiceNew />} /></Route></Routes>, { route: "/invoices/new" });
    await screen.findByRole("option", { name: /PO-2026-00007/ });
    await userEvent.type(screen.getByLabelText("Invoice number"), "INV-1001");
    await userEvent.selectOptions(screen.getByLabelText("Purchase order"), "7");
    await userEvent.click(await screen.findByRole("button", { name: "Submit invoice" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("at least one line");
    expect(post).not.toHaveBeenCalled();
    await userEvent.type(screen.getByLabelText("Billed quantity line 1"), "100");
    await userEvent.click(screen.getByRole("button", { name: "Submit invoice" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("already been submitted");
  });
});

describe("Invoice detail workflow", () => {
  it("offers matching and rejecting on a submitted invoice, and runs matching", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    detail("AP_CLERK");
    await screen.findByRole("button", { name: "Run matching" });
    expect(buttons()).toEqual(expect.arrayContaining(["Run matching", "Reject"]));
    expect(buttons()).not.toContain("Approve");
    await userEvent.click(screen.getByRole("button", { name: "Run matching" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/invoices/5/match/"));
    expect(await screen.findByRole("status")).toHaveTextContent("Matching complete.");
  });

  it("shows exceptions and resolves one with a written note", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    detail("AP_CLERK", { invoice: { ...INVOICE, status: "EXCEPTION" }, exceptions: [EXC] });
    expect(await screen.findByText("PRICE_VARIANCE")).toBeInTheDocument();
    await userEvent.click(screen.getByRole("button", { name: "Resolve" }));
    const submit = screen.getByRole("button", { name: "Resolve exception" });
    expect(submit).toBeDisabled(); // a note is mandatory
    await userEvent.type(screen.getByLabelText("Why is this discrepancy acceptable?"), "Vendor price rise agreed");
    await userEvent.click(submit);
    await waitFor(() => expect(post).toHaveBeenCalledWith("/match-exceptions/21/resolve/", { note: "Vendor price rise agreed" }));
  });

  it("rejects an invoice with a reason", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    detail("ADMIN");
    await userEvent.click(await screen.findByRole("button", { name: "Reject" }));
    await userEvent.type(screen.getByLabelText("Reason for rejecting this invoice"), "Wrong prices");
    await userEvent.click(screen.getByRole("button", { name: "Reject invoice" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/invoices/5/reject/", { reason: "Wrong prices" }));
  });

  it("sends a matched invoice for approval", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    detail("AP_CLERK", { invoice: { ...INVOICE, status: "MATCHED" } });
    await userEvent.click(await screen.findByRole("button", { name: "Send for approval" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/invoices/5/submit-for-approval/"));
    expect(buttons()).not.toContain("Run matching");
  });

  it("lets an approver approve or decline (with a reason) only while pending approval", async () => {
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    detail("APPROVER", { invoice: { ...INVOICE, status: "PENDING_APPROVAL" }, approvals: [{ id: 1, level: 1, decision: "PENDING", approver_email: null, comment: "", decided_at: null }] });
    await screen.findByRole("button", { name: "Approve" });
    expect(buttons()).not.toContain("Run matching"); // approvers do not match or reject
    await userEvent.click(screen.getByRole("button", { name: "Decline" }));
    await userEvent.type(screen.getByLabelText("Reason for declining"), "Wrong cost centre");
    await userEvent.click(screen.getByRole("button", { name: "Decline invoice" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/invoices/5/decline/", { comment: "Wrong cost centre" }));
  });

  it("shows the API's reason when a self-approval is refused", async () => {
    vi.spyOn(api, "post").mockRejectedValue(apiError(403, { code: "permission_denied", message: "You cannot approve an invoice that you submitted.", details: {} }));
    detail("ADMIN", { invoice: { ...INVOICE, status: "PENDING_APPROVAL" } });
    await userEvent.click(await screen.findByRole("button", { name: "Approve" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("cannot approve an invoice that you submitted");
  });

  it("gives a viewer no actions but still shows history", async () => {
    detail("VIEWER", { history: [{ id: 1, actor_email: "clerk@x.com", summary: "Invoice INV-1001 submitted", created_at: "2026-03-05T09:00:00Z" }] });
    expect(await screen.findByText("Invoice INV-1001 submitted")).toBeInTheDocument();
    expect(buttons()).toEqual([]); // no actions at all for a read-only role
  });
});
