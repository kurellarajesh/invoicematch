import { useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../components/Alert";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { usePaginated } from "../hooks/usePaginated";
import { formatDateTime } from "../utils/format";

const CODES = ["PRICE_VARIANCE", "NOT_RECEIVED", "QTY_EXCEEDS_RECEIVED", "QTY_EXCEEDS_ORDERED", "INVOICE_BEFORE_PO"];

export default function Exceptions() {
  const [status, setStatus] = useState("OPEN");
  const [code, setCode] = useState("");
  const list = usePaginated("/match-exceptions/", { status, code });

  return (
    <div>
      <h1>Exception queue</h1>
      <p className="muted">Discrepancies found while matching invoices. Open an invoice to review and resolve them.</p>
      <Alert>{list.error}</Alert>
      <div className="filters">
        <select aria-label="Status filter" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="OPEN">Open</option>
          <option value="RESOLVED">Resolved</option>
          <option value="">All</option>
        </select>
        <select aria-label="Issue filter" value={code} onChange={(e) => setCode(e.target.value)}>
          <option value="">All issues</option>
          {CODES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </div>
      <table>
        <thead><tr><th>Issue</th><th>Detail</th><th>Found</th><th>Status</th><th /></tr></thead>
        <tbody>
          {list.items.map((x) => (
            <tr key={x.id}>
              <td><span className="badge bad">{x.code}</span></td>
              <td>{x.message}</td>
              <td>{formatDateTime(x.created_at)}</td>
              <td><StatusBadge status={x.status} /></td>
              <td><Link to={`/invoices/${x.invoice}`}>Review invoice</Link></td>
            </tr>
          ))}
          {!list.loading && list.items.length === 0 && <tr><td colSpan="5" className="muted">No exceptions found.</td></tr>}
        </tbody>
      </table>
      <Pagination page={list.page} totalPages={list.totalPages} onChange={list.setPage} />
    </div>
  );
}
