import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import Alert from "../components/Alert";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../auth/AuthContext";
import { formatDate, formatMoney } from "../utils/format";

const qty = (v) => Number(v).toLocaleString("en-IN", { maximumFractionDigits: 3 });

export default function PurchaseOrderDetail() {
  const { id } = useParams();
  const { hasRole } = useAuth();
  const canWrite = hasRole("ADMIN", "AP_CLERK");
  const [po, setPo] = useState(null);
  const [receipts, setReceipts] = useState([]);
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [receiving, setReceiving] = useState(null); // null, or { [lineId]: quantity }

  const load = useCallback(async () => {
    try {
      const [poRes, receiptRes] = await Promise.all([
        api.get(`/purchase-orders/${id}/`),
        api.get("/goods-receipts/", { params: { purchase_order: id } }),
      ]);
      setPo(poRes.data);
      setReceipts(receiptRes.data.results);
    } catch (e) {
      setError(errorMessage(e));
    }
  }, [id]);

  useEffect(() => { load(); }, [load]);

  async function act(action) {
    setError(""); setNotice("");
    try {
      await api.post(`/purchase-orders/${id}/${action}/`);
      setNotice(action === "issue" ? "Purchase order issued." : "Purchase order cancelled.");
      await load();
    } catch (e) {
      setError(errorMessage(e));
    }
  }

  async function submitReceipt(e) {
    e.preventDefault();
    setError(""); setNotice("");
    const lines = Object.entries(receiving)
      .filter(([, q]) => Number(q) > 0)
      .map(([poLine, q]) => ({ po_line: Number(poLine), quantity_received: q }));
    if (lines.length === 0) {
      setError("Enter a received quantity for at least one line.");
      return;
    }
    try {
      await api.post("/goods-receipts/", { purchase_order: Number(id), lines });
      setReceiving(null);
      setNotice("Goods receipt recorded.");
      await load();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  if (!po) return error ? <Alert>{error}</Alert> : <p className="muted">Loading...</p>;
  const receivable = ["ISSUED", "PARTIALLY_RECEIVED"].includes(po.status);

  return (
    <div>
      <p><Link to="/purchase-orders">&larr; Purchase orders</Link></p>
      <div className="row spread">
        <h1>{po.po_number} <StatusBadge status={po.status} /></h1>
        {canWrite && (
          <div className="row">
            {po.status === "DRAFT" && <button onClick={() => act("issue")}>Issue</button>}
            {["DRAFT", "ISSUED"].includes(po.status) && <button className="danger" onClick={() => act("cancel")}>Cancel PO</button>}
            {receivable && !receiving && (
              <button onClick={() => setReceiving(Object.fromEntries(po.lines.map((l) => [l.id, ""])))}>Record goods receipt</button>
            )}
          </div>
        )}
      </div>
      <Alert kind="success">{notice}</Alert>
      <Alert>{error}</Alert>

      <div className="card">
        <div className="grid2">
          <div><span className="muted">Vendor</span><br />{po.vendor_name}</div>
          <div><span className="muted">Order date</span><br />{formatDate(po.order_date)}</div>
          <div><span className="muted">Expected</span><br />{formatDate(po.expected_date)}</div>
          <div><span className="muted">Total</span><br /><strong>{formatMoney(po.total_amount, po.currency)}</strong></div>
        </div>
        {po.notes && <p className="muted">{po.notes}</p>}
      </div>

      <form onSubmit={submitReceipt}>
        <table>
          <thead>
            <tr><th>#</th><th>Description</th><th className="num">Ordered</th><th className="num">Received</th><th className="num">Unit price</th><th className="num">Line total</th>{receiving && <th className="num">Receive now</th>}</tr>
          </thead>
          <tbody>
            {po.lines.map((l) => {
              const remaining = Number(l.quantity) - Number(l.received_quantity);
              return (
                <tr key={l.id}>
                  <td>{l.line_number}</td><td>{l.description}</td>
                  <td className="num">{qty(l.quantity)} {l.unit}</td><td className="num">{qty(l.received_quantity)}</td>
                  <td className="num">{formatMoney(l.unit_price, po.currency)}</td><td className="num">{formatMoney(l.line_total, po.currency)}</td>
                  {receiving && (
                    <td className="num">
                      <input aria-label={`Receive line ${l.line_number}`} type="number" step="0.001" min="0" max={remaining} disabled={remaining <= 0}
                        value={receiving[l.id]} onChange={(e) => setReceiving({ ...receiving, [l.id]: e.target.value })} style={{ width: 90 }} />
                      <div className="muted" style={{ fontSize: ".75rem" }}>{qty(remaining)} left</div>
                    </td>
                  )}
                </tr>
              );
            })}
          </tbody>
        </table>
        {receiving && (
          <div className="row" style={{ marginTop: ".8rem" }}>
            <button type="submit">Save receipt</button>
            <button type="button" className="secondary" onClick={() => setReceiving(null)}>Cancel</button>
          </div>
        )}
      </form>

      <h2>Goods receipts</h2>
      {receipts.length === 0 ? <p className="muted">Nothing received yet.</p> : (
        <table>
          <thead><tr><th>Receipt</th><th>Date</th><th>Lines</th></tr></thead>
          <tbody>
            {receipts.map((r) => (
              <tr key={r.id}><td>{r.receipt_number}</td><td>{formatDate(r.received_date)}</td><td>{r.lines.length}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
