import { screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { Route, Routes } from "react-router-dom";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { api } from "../api/client";
import { ProtectedRoute } from "../auth/ProtectedRoute";
import { page, signIn } from "../test/helpers";
import { apiError, renderAt } from "../test/utils";
import PurchaseOrderDetail from "./PurchaseOrderDetail";
import PurchaseOrderNew from "./PurchaseOrderNew";
import PurchaseOrders from "./PurchaseOrders";
import Vendors from "./Vendors";

const VENDOR = { id: 1, code: "ACME", name: "Acme Supplies", email: "ap@acme.com", tax_id: "29ABC", payment_terms_days: 30, is_active: true };
const PO = {
  id: 7, po_number: "PO-2026-00007", vendor: 1, vendor_name: "Acme Supplies", status: "ISSUED", order_date: "2026-03-01", expected_date: null,
  currency: "INR", notes: "", total_amount: "20750.00",
  lines: [
    { id: 11, line_number: 1, description: "Steel rods", unit: "KG", quantity: "100.000", received_quantity: "40.000", unit_price: "55.50", line_total: "5550.00" },
    { id: 12, line_number: 2, description: "Cement", unit: "BAG", quantity: "40.000", received_quantity: "0.000", unit_price: "380.00", line_total: "15200.00" },
  ],
};

const wrap = (path, element, route) =>
  renderAt(
    <Routes>
      <Route element={<ProtectedRoute />}><Route path={path} element={element} /></Route>
    </Routes>,
    { route }
  );

beforeEach(() => vi.restoreAllMocks());

describe("Vendors", () => {
  it("lists vendors and lets a clerk create one", async () => {
    signIn("AP_CLERK", { "/vendors/": page([VENDOR]) });
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    wrap("/vendors", <Vendors />, "/vendors");
    expect(await screen.findByText("Acme Supplies")).toBeInTheDocument();

    await userEvent.click(screen.getByRole("button", { name: "New vendor" }));
    const form = screen.getByRole("form", { name: "New vendor" });
    await userEvent.type(within(form).getByLabelText("Name"), "Beta Metals");
    await userEvent.type(within(form).getByLabelText("Code"), "BETA");
    await userEvent.click(within(form).getByRole("button", { name: "Save vendor" }));
    await waitFor(() => expect(post).toHaveBeenCalled());
    expect(post.mock.calls[0][0]).toBe("/vendors/");
    expect(post.mock.calls[0][1]).toMatchObject({ name: "Beta Metals", code: "BETA", payment_terms_days: 30 });
  });

  it("hides write actions from a viewer", async () => {
    signIn("VIEWER", { "/vendors/": page([VENDOR]) });
    wrap("/vendors", <Vendors />, "/vendors");
    expect(await screen.findByText("Acme Supplies")).toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "New vendor" })).not.toBeInTheDocument();
    expect(screen.queryByRole("button", { name: "Deactivate" })).not.toBeInTheDocument();
  });

  it("deactivates after confirmation and shows field errors from the server", async () => {
    signIn("ADMIN", { "/vendors/": page([VENDOR]) });
    vi.spyOn(window, "confirm").mockReturnValue(true);
    const del = vi.spyOn(api, "delete").mockResolvedValue({});
    wrap("/vendors", <Vendors />, "/vendors");
    await userEvent.click(await screen.findByRole("button", { name: "Deactivate" }));
    await waitFor(() => expect(del).toHaveBeenCalledWith("/vendors/1/"));

    vi.spyOn(api, "post").mockRejectedValue(apiError(409, { code: "conflict", message: "A vendor with code ACME already exists.", details: {} }));
    await userEvent.click(screen.getByRole("button", { name: "New vendor" }));
    const form = screen.getByRole("form", { name: "New vendor" });
    await userEvent.type(within(form).getByLabelText("Name"), "Dup");
    await userEvent.type(within(form).getByLabelText("Code"), "ACME");
    await userEvent.click(within(form).getByRole("button", { name: "Save vendor" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("already exists");
  });
});

describe("Purchase orders", () => {
  it("lists purchase orders with links to the detail page", async () => {
    signIn("VIEWER", { "/purchase-orders/": page([PO]) });
    wrap("/purchase-orders", <PurchaseOrders />, "/purchase-orders");
    expect(await screen.findByRole("link", { name: "PO-2026-00007" })).toHaveAttribute("href", "/purchase-orders/7");
    expect(screen.queryByRole("link", { name: "New purchase order" })).not.toBeInTheDocument();
  });

  it("builds a purchase order with several lines and posts the right payload", async () => {
    signIn("AP_CLERK", { "/vendors/": page([VENDOR]) });
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: { id: 9 } });
    renderAt(
      <Routes>
        <Route element={<ProtectedRoute />}>
          <Route path="/purchase-orders/new" element={<PurchaseOrderNew />} />
          <Route path="/purchase-orders/:id" element={<p>detail page</p>} />
        </Route>
      </Routes>,
      { route: "/purchase-orders/new" }
    );
    await screen.findByRole("option", { name: "ACME - Acme Supplies" });
    await userEvent.selectOptions(screen.getByLabelText("Vendor"), "1");
    await userEvent.type(screen.getByLabelText("Description 1"), "Steel rods");
    await userEvent.type(screen.getByLabelText("Quantity 1"), "100");
    await userEvent.type(screen.getByLabelText("Unit price 1"), "55.50");
    await userEvent.click(screen.getByRole("button", { name: "Add line" }));
    await userEvent.type(screen.getByLabelText("Description 2"), "Cement");
    await userEvent.type(screen.getByLabelText("Quantity 2"), "40");
    await userEvent.type(screen.getByLabelText("Unit price 2"), "380");
    expect(screen.getAllByText("₹20,750.00").length).toBeGreaterThan(0); // live total: 5,550 + 15,200
    await userEvent.click(screen.getByRole("button", { name: "Create draft purchase order" }));
    expect(await screen.findByText("detail page")).toBeInTheDocument();
    expect(post).toHaveBeenCalledWith("/purchase-orders/", {
      vendor: 1, notes: "",
      lines: [
        { description: "Steel rods", unit: "EA", quantity: "100", unit_price: "55.50" },
        { description: "Cement", unit: "EA", quantity: "40", unit_price: "380" },
      ],
    });
  });

  it("detail page records a receipt, sending only lines with a quantity", async () => {
    signIn("AP_CLERK", { "/purchase-orders/7/": PO, "/goods-receipts/": page([]) });
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    wrap("/purchase-orders/:id", <PurchaseOrderDetail />, "/purchase-orders/7");
    await screen.findByText("PO-2026-00007");
    await userEvent.click(screen.getByRole("button", { name: "Record goods receipt" }));
    expect(screen.getByText("60 left")).toBeInTheDocument(); // 100 ordered - 40 received
    await userEvent.type(screen.getByLabelText("Receive line 1"), "60");
    await userEvent.click(screen.getByRole("button", { name: "Save receipt" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/goods-receipts/", { purchase_order: 7, lines: [{ po_line: 11, quantity_received: "60" }] }));
    expect(await screen.findByRole("status")).toHaveTextContent("Goods receipt recorded.");
  });

  it("refuses an empty receipt locally and shows API errors for over-receiving", async () => {
    signIn("AP_CLERK", { "/purchase-orders/7/": PO, "/goods-receipts/": page([]) });
    const post = vi.spyOn(api, "post").mockRejectedValue(apiError(409, { code: "conflict", message: "Line 1: only 60 remaining to receive.", details: {} }));
    wrap("/purchase-orders/:id", <PurchaseOrderDetail />, "/purchase-orders/7");
    await userEvent.click(await screen.findByRole("button", { name: "Record goods receipt" }));
    await userEvent.click(screen.getByRole("button", { name: "Save receipt" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("at least one line");
    expect(post).not.toHaveBeenCalled();
    await userEvent.type(screen.getByLabelText("Receive line 1"), "60");
    await userEvent.click(screen.getByRole("button", { name: "Save receipt" }));
    expect(await screen.findByRole("alert")).toHaveTextContent("only 60 remaining");
  });

  it("offers Issue only on drafts and hides actions from viewers", async () => {
    signIn("AP_CLERK", { "/purchase-orders/7/": { ...PO, status: "DRAFT" }, "/goods-receipts/": page([]) });
    const post = vi.spyOn(api, "post").mockResolvedValue({ data: {} });
    wrap("/purchase-orders/:id", <PurchaseOrderDetail />, "/purchase-orders/7");
    await userEvent.click(await screen.findByRole("button", { name: "Issue" }));
    await waitFor(() => expect(post).toHaveBeenCalledWith("/purchase-orders/7/issue/"));
    expect(screen.queryByRole("button", { name: "Record goods receipt" })).not.toBeInTheDocument();
  });

  it("shows no actions to a viewer", async () => {
    signIn("VIEWER", { "/purchase-orders/7/": PO, "/goods-receipts/": page([]) });
    wrap("/purchase-orders/:id", <PurchaseOrderDetail />, "/purchase-orders/7");
    await screen.findByText("PO-2026-00007");
    expect(screen.queryByRole("button", { name: /Issue|Cancel PO|Record goods receipt/ })).not.toBeInTheDocument();
  });
});
