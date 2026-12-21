import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import Alert from "../components/Alert";
import ReasonForm from "../components/ReasonForm";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../auth/AuthContext";
import { formatDate, formatDateTime, formatMoney } from "../utils/format";

const qty = (v) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: 3 });

export default function InvoiceDetail() {
  const { id } = useParams();
  const { hasRole } = useAuth();
  const clerk = hasRole("ADMIN", "AP_CLERK");
  const approver = hasRole("APPROVER", "ADMIN");
  const [invoice, setInvoice] = useState(null);
  const [exceptions, setExceptions] = useState([]);
  const [approvals, setApprovals] = useState([]);
  const [history, setHistory] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [panel, setPanel] = useState(null); // "reject" | "decline" | { resolve: exceptionId }

  const load = useCallback(async () => {
    try {
      const [inv, exc, app, hist] = await Promise.all([
        api.get(`/invoices/${id}/`),
        api.get("/match-exceptions/", { params: { invoice: id, page_size: 100 } }),
        api.get(`/invoices/${id}/approvals/`),
        api.get(`/invoices/${id}/history/`),
      ]);
      setInvoice(inv.data); setExceptions(exc.data.results); setApprovals(app.data); setHistory(hist.data);
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  async function run(request, success) {
    setError(""); setNotice("");
    try {
      await request();
      setNotice(success);
      setPanel(null);
      await load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  if (!invoice) return error ? <Alert>{error}</Alert> : <p className="muted">Loading...</p>;

  const s = invoice.status;
  const open = exceptions.filter((x) => x.status === "OPEN");

  return (
    <div>
      <p><Link to="/invoices">&larr; Invoices</Link></p>
      <div className="row spread">
        <h1>{invoice.invoice_number} <StatusBadge status={s} /></h1>
        <div className="row">
          {clerk && ["SUBMITTED", "EXCEPTION"].includes(s) && (
            <button onClick={() => run(() => api.post(`/invoices/${id}/match/`), "Matching complete.")}>Run matching</button>
          )}
          {clerk && s === "MATCHED" && (
            <button onClick={() => run(() => api.post(`/invoices/${id}/submit-for-approval/`), "Sent for approval.")}>Send for approval</button>
          )}
          {clerk && ["SUBMITTED", "EXCEPTION"].includes(s) && <button className="danger" onClick={() => setPanel("reject")}>Reject</button>}
          {approver && s === "PENDING_APPROVAL" && (
            <>
              <button onClick={() => run(() => api.post(`/invoices/${id}/approve/`, {}), "Approved.")}>Approve</button>
              <button className="danger" onClick={() => setPanel("decline")}>Decline</button>
            </>
          )}
        </div>
      </div>
      <Alert kind="success">{notice}</Alert>
      <Alert>{error}</Alert>

      {panel === "reject" && (
        <ReasonForm label="Reason for rejecting this invoice" submitLabel="Reject invoice" danger onCancel={() => setPanel(null)}
          onSubmit={(reason) => run(() => api.post(`/invoices/${id}/reject/`, { reason }), "Invoice rejected.")} />
      )}
      {panel === "decline" && (
        <ReasonForm label="Reason for declining" submitLabel="Decline invoice" danger onCancel={() => setPanel(null)}
          onSubmit={(comment) => run(() => api.post(`/invoices/${id}/decline/`, { comment }), "Invoice declined.")} />
      )}
      {panel?.resolve && (
        <ReasonForm label="Why is this discrepancy acceptable?" submitLabel="Resolve exception" onCancel={() => setPanel(null)}
          onSubmit={(note) => run(() => api.post(`/match-exceptions/${panel.resolve}/resolve/`, { note }), "Exception resolved.")} />
      )}

      <div className="card">
        <div className="grid2">
          <div><span className="muted">Vendor</span><br />{invoice.vendor_name}</div>
          <div><span className="muted">Purchase order</span><br /><Link to={`/purchase-orders/${invoice.purchase_order}`}>{invoice.po_number}</Link></div>
          <div><span className="muted">Invoice date</span><br />{formatDate(invoice.invoice_date)}</div>
          <div><span className="muted">Due date</span><br />{formatDate(invoice.due_date)}</div>
          <div><span className="muted">Subtotal / tax</span><br />{formatMoney(invoice.subtotal, invoice.currency)} / {formatMoney(invoice.tax_amount, invoice.currency)}</div>
          <div><span className="muted">Total</span><br /><strong>{formatMoney(invoice.total_amount, invoice.currency)}</strong></div>
        </div>
        {invoice.rejection_reason && <Alert>Rejected: {invoice.rejection_reason}</Alert>}
      </div>

      <table>
        <thead><tr><th>#</th><th>Description</th><th className="num">Qty</th><th className="num">Unit price</th><th className="num">Line total</th></tr></thead>
        <tbody>
          {invoice.lines.map((l) => (
            <tr key={l.id}><td>{l.line_number}</td><td>{l.description}</td><td className="num">{qty(l.quantity)}</td>
              <td className="num">{formatMoney(l.unit_price, invoice.currency)}</td><td className="num">{formatMoney(l.line_total, invoice.currency)}</td></tr>
          ))}
        </tbody>
      </table>

      {exceptions.length > 0 && (
        <>
          <h2>Matching exceptions ({open.length} open)</h2>
          <table>
            <thead><tr><th>Issue</th><th>Detail</th><th className="num">Expected</th><th className="num">Actual</th><th>Status</th>{clerk && <th />}</tr></thead>
            <tbody>
              {exceptions.map((x) => (
                <tr key={x.id}>
                  <td><span className="badge bad">{x.code}</span></td>
                  <td>{x.message}{x.resolution_note && <div className="muted">Resolved: {x.resolution_note}</div>}</td>
                  <td className="num">{x.expected}</td><td className="num">{x.actual}</td>
                  <td><StatusBadge status={x.status} /></td>
                  {clerk && <td>{x.status === "OPEN" && s === "EXCEPTION" && <button className="secondary small" onClick={() => setPanel({ resolve: x.id })}>Resolve</button>}</td>}
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      {approvals.length > 0 && (
        <>
          <h2>Approvals</h2>
          <table>
            <thead><tr><th>Level</th><th>Decision</th><th>By</th><th>Comment</th><th>When</th></tr></thead>
            <tbody>
              {approvals.map((a) => (
                <tr key={a.id}><td>{a.level}</td><td>{a.decision}</td><td>{a.approver_email || "-"}</td><td>{a.comment || "-"}</td><td>{formatDateTime(a.decided_at)}</td></tr>
              ))}
            </tbody>
          </table>
        </>
      )}

      <h2>History</h2>
      <table>
        <tbody>
          {history.map((h) => <tr key={h.id}><td>{formatDateTime(h.created_at)}</td><td>{h.actor_email || "system"}</td><td>{h.summary}</td></tr>)}
        </tbody>
      </table>
    </div>
  );
}
