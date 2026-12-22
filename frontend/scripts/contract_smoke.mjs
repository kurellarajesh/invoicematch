// Replays the exact request shapes the React pages send against a live Django API.
// Usage: node scripts/contract_smoke.mjs   (Django on :8000 with users admin/clerk/approver/viewer@example.com)
import axios from "axios";

const BASE = "http://127.0.0.1:8000/api/v1";
const PASSWORD = "Str0ng-Pass!42";
let failures = 0;
const check = (ok, msg) => { console.log(`${ok ? "PASS" : "FAIL"}  ${msg}`); if (!ok) failures++; };

async function client(email, password = PASSWORD) {
  const { data } = await axios.post(`${BASE}/auth/login/`, { email, password });
  return axios.create({ baseURL: BASE, headers: { Authorization: `Bearer ${data.access}` }, validateStatus: () => true });
}
const [admin, clerk, approver, viewer] = await Promise.all(
  ["admin", "clerk", "approver", "viewer"].map((n) => client(`${n}@example.com`))
);

// --- Vendors page payload (blank optional fields are sent as empty strings) ---
let r = await clerk.post("/vendors/", { name: "Contract Co", code: "CONTRACT", email: "", phone: "", tax_id: "", address: "", payment_terms_days: 30 });
check(r.status === 201, "vendor create with blank optional fields");
const vendor = r.data;
r = await viewer.post("/vendors/", { name: "x", code: "XX" });
check(r.status === 403, "viewer cannot create vendor (UI hides the button too)");
r = await clerk.get("/vendors/", { params: { search: "", is_active: "true", page: 1 } });
check(r.status === 200 && r.data.count >= 1 && Array.isArray(r.data.results), "vendor list with usePaginated params");

// --- Purchase order page payload ---
r = await clerk.post("/purchase-orders/", { vendor: vendor.id, notes: "", lines: [
  { description: "Steel rods", unit: "EA", quantity: "100", unit_price: "55.50" },
  { description: "Cement", unit: "EA", quantity: "40", unit_price: "380" }] });
check(r.status === 201 && r.data.status === "DRAFT", "PO create as the page builds it");
const po = r.data;
r = await clerk.post(`/purchase-orders/${po.id}/issue/`);
check(r.status === 200 && r.data.status === "ISSUED", "PO issue (no body)");
r = await clerk.get("/goods-receipts/", { params: { purchase_order: po.id } });
check(r.status === 200 && r.data.results.length === 0, "receipts list filtered by PO");
r = await clerk.post("/goods-receipts/", { purchase_order: po.id, lines: [
  { po_line: po.lines[0].id, quantity_received: "100" }, { po_line: po.lines[1].id, quantity_received: "40" }] });
check(r.status === 201, "goods receipt payload");
r = await clerk.get(`/purchase-orders/${po.id}/`);
check(r.data.status === "FULLY_RECEIVED" && r.data.lines[0].received_quantity === "100.000", "PO detail shows received quantities");

// --- Invoice submit page payload ---
const today = new Date().toISOString().slice(0, 10);
const invPayload = (n, price = "55.50") => ({ invoice_number: n, purchase_order: po.id, invoice_date: today, tax_amount: "0", notes: "",
  lines: [{ po_line: po.lines[0].id, quantity: "100", unit_price: price }, { po_line: po.lines[1].id, quantity: "40", unit_price: "380.00" }] });
r = await clerk.post("/invoices/", invPayload("c-1"));
check(r.status === 201 && r.data.invoice_number === "C-1", "invoice submit as the page builds it");
const inv = r.data;
r = await clerk.post("/invoices/", invPayload("C-1"));
check(r.status === 409 && /already been submitted/.test(r.data.error.message), "duplicate invoice gives the message the page shows");

// --- Invoice detail page calls ---
r = await clerk.post(`/invoices/${inv.id}/match/`);
check(r.status === 200 && r.data.invoice.status === "MATCHED", "run matching");
const calls = await Promise.all([
  clerk.get(`/invoices/${inv.id}/`), clerk.get("/match-exceptions/", { params: { invoice: inv.id, page_size: 100 } }),
  clerk.get(`/invoices/${inv.id}/approvals/`), clerk.get(`/invoices/${inv.id}/history/`)]);
check(calls.every((c) => c.status === 200), "the four calls the detail page makes in parallel");
check(calls[3].data.map((h) => h.action).join() === "invoice.submitted,invoice.matched", "history timeline");

// --- Exception + resolve + reject flows (own PO, so its goods are not already claimed by C-1) ---
r = await clerk.post("/purchase-orders/", { vendor: vendor.id, notes: "", lines: [{ description: "Pipes", unit: "EA", quantity: "100", unit_price: "55.50" }] });
const po2 = r.data;
await clerk.post(`/purchase-orders/${po2.id}/issue/`);
await clerk.post("/goods-receipts/", { purchase_order: po2.id, lines: [{ po_line: po2.lines[0].id, quantity_received: "100" }] });
r = await clerk.post("/invoices/", { invoice_number: "c-2", purchase_order: po2.id, invoice_date: today, tax_amount: "0", notes: "",
  lines: [{ po_line: po2.lines[0].id, quantity: "100", unit_price: "99.00" }] });
const bad = r.data;
await clerk.post(`/invoices/${bad.id}/match/`);
r = await clerk.get("/match-exceptions/", { params: { status: "OPEN", page: 1 } });
const exc = r.data.results.find((e) => e.invoice === bad.id);
check(Boolean(exc) && exc.code === "PRICE_VARIANCE" && exc.line_number === 1, "exception queue lists the price variance");
r = await clerk.post(`/match-exceptions/${exc.id}/resolve/`, { note: "Agreed with vendor" });
check(r.status === 200 && r.data.status === "RESOLVED", "resolve with note");
r = await clerk.get(`/invoices/${bad.id}/`);
check(r.data.status === "MATCHED", "invoice returns to Matched once its exceptions are resolved");
r = await clerk.post("/invoices/", { ...invPayload("C-3"), lines: [{ po_line: po.lines[0].id, quantity: "5", unit_price: "55.50" }] });
r = await clerk.post(`/invoices/${r.data.id}/reject/`, { reason: "Wrong prices" });
check(r.status === 200 && r.data.status === "REJECTED" && r.data.rejection_reason === "Wrong prices", "reject with reason");

// --- Approvals ---
r = await clerk.post(`/invoices/${inv.id}/submit-for-approval/`);
check(r.status === 200 && r.data.status === "PENDING_APPROVAL", "send for approval");
r = await approver.get("/approvals/queue/");
check(r.status === 200 && r.data.some((q) => q.invoice === inv.id && q.invoice_number === "C-1"), "approver queue item shape");
r = await clerk.get("/approvals/queue/");
check(r.status === 403, "clerk cannot read the approver queue");
r = await approver.post(`/invoices/${inv.id}/approve/`, {});
check(r.status === 200 && r.data.status === "APPROVED", "approve with empty body");
r = await clerk.post(`/invoices/${bad.id}/submit-for-approval/`);
r = await approver.post(`/invoices/${bad.id}/decline/`, { comment: "Wrong cost centre" });
check(r.status === 200 && r.data.status === "REJECTED", "decline with comment");

// --- Dashboard ---
r = await viewer.get("/dashboard/");
const d = r.data;
check(r.status === 200 && d.invoices.total === 3 && d.invoices.by_status.APPROVED === 1, "dashboard counts");
check(typeof d.invoices.amount_by_status.APPROVED === "string" && d.invoices.amount_by_status.APPROVED === "20750.00", "dashboard money is an exact string");
check(d.top_vendors[0].vendor === "Contract Co" && typeof d.top_vendors[0].amount === "string", "dashboard top vendors");
check(Array.isArray(d.recent_activity) && d.recent_activity[0].summary, "dashboard recent activity");

// --- Admin pages ---
r = await admin.get("/users/", { params: {} });
check(r.status === 200 && Array.isArray(r.data) && r.data.length === 4, "users list is a plain array");
const viewerUser = r.data.find((u) => u.email === "viewer@example.com");
r = await admin.patch(`/users/${viewerUser.id}/role/`, { role: "VIEWER", is_active: true });
check(r.status === 200, "role update payload");
r = await admin.get("/matching-rules/");
check(r.status === 200 && r.data.second_approval_threshold === "50000.00", "rules load");
r = await admin.patch("/matching-rules/", { quantity_tolerance_pct: "2.00", price_tolerance_pct: "3", second_approval_threshold: "50000.00" });
check(r.status === 200 && r.data.price_tolerance_pct === "3.00", "rules save payload");
r = await admin.patch("/matching-rules/", { price_tolerance_pct: "150" });
check(r.status === 400 && r.data.error.details.price_tolerance_pct, "rules validation error shape for field errors");
r = await admin.get("/audit-logs/", { params: { entity_type: "invoice", page: 1 } });
check(r.status === 200 && r.data.count > 0, "audit log with filters");
r = await clerk.get("/audit-logs/");
check(r.status === 403, "audit log is admin-only");

// --- Profile + chat ---
r = await viewer.patch("/auth/me/", { first_name: "Vi", last_name: "Er", phone: "" });
check(r.status === 200 && r.data.first_name === "Vi", "profile update with blank phone");
r = await viewer.post("/chat/", { message: "How do I match an invoice?" });
check(r.status === 200 && r.data.role === "assistant" && r.data.content, "chat reply shape");
r = await viewer.get("/chat/history/");
check(r.data.length === 2, "chat history has both messages");
r = await viewer.delete("/chat/history/");
check(r.status === 204, "chat clear");
r = await viewer.post("/auth/change-password/", { current_password: PASSWORD, new_password: "Brand-New-Pass#77" });
check(r.status === 204, "change password");
r = await axios.post(`${BASE}/auth/login/`, { email: "viewer@example.com", password: "Brand-New-Pass#77" }, { validateStatus: () => true });
check(r.status === 200, "login with the new password");

console.log(failures ? `\n${failures} CHECK(S) FAILED` : "\nALL CONTRACT CHECKS PASSED");
process.exit(failures ? 1 : 0);
