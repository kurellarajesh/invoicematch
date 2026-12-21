/** Money arrives from the API as exact strings ("20750.00"); format only for display. */
export function formatMoney(value, currency = "INR") {
  if (value === null || value === undefined || value === "") return "-";
  const number = Number(value);
  if (Number.isNaN(number)) return String(value);
  return number.toLocaleString("en-IN", { style: "currency", currency, minimumFractionDigits: 2 });
}

export function formatDate(value) {
  if (!value) return "-";
  return new Date(value).toLocaleDateString("en-IN", { day: "2-digit", month: "short", year: "numeric" });
}

export function formatDateTime(value) {
  if (!value) return "-";
  return new Date(value).toLocaleString("en-IN", { day: "2-digit", month: "short", hour: "2-digit", minute: "2-digit" });
}

export const STATUS_LABELS = {
  SUBMITTED: "Submitted", MATCHED: "Matched", EXCEPTION: "Exception", PENDING_APPROVAL: "Pending approval",
  APPROVED: "Approved", REJECTED: "Rejected", DRAFT: "Draft", ISSUED: "Issued", PARTIALLY_RECEIVED: "Partially received",
  FULLY_RECEIVED: "Fully received", CANCELLED: "Cancelled", OPEN: "Open", RESOLVED: "Resolved",
};

const TONE = {
  APPROVED: "ok", MATCHED: "ok", RESOLVED: "ok", FULLY_RECEIVED: "ok",
  REJECTED: "bad", EXCEPTION: "bad", CANCELLED: "bad", OPEN: "bad",
  PENDING_APPROVAL: "warn", PARTIALLY_RECEIVED: "warn", SUBMITTED: "info", ISSUED: "info",
};

export const statusTone = (status) => TONE[status] || "";
