import { useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../components/Alert";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../auth/AuthContext";
import { usePaginated } from "../hooks/usePaginated";
import { formatDate, formatMoney, STATUS_LABELS } from "../utils/format";

const STATUSES = ["SUBMITTED", "MATCHED", "EXCEPTION", "PENDING_APPROVAL", "APPROVED", "REJECTED"];

export default function Invoices() {
  const { hasRole } = useAuth();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const list = usePaginated("/invoices/", { search, status });

  return (
    <div>
      <div className="row spread">
        <h1>Invoices</h1>
        {hasRole("ADMIN", "AP_CLERK") && <Link className="btn" to="/invoices/new">Submit invoice</Link>}
      </div>
      <Alert>{list.error}</Alert>
      <div className="filters">
        <input aria-label="Search invoices" placeholder="Search invoice number or vendor" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Status filter" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
        </select>
      </div>
      <table>
        <thead><tr><th>Invoice</th><th>Vendor</th><th>PO</th><th>Date</th><th>Due</th><th className="num">Total</th><th>Status</th></tr></thead>
        <tbody>
          {list.items.map((inv) => (
            <tr key={inv.id}>
              <td><Link to={`/invoices/${inv.id}`}>{inv.invoice_number}</Link></td>
              <td>{inv.vendor_name}</td><td>{inv.po_number}</td>
              <td>{formatDate(inv.invoice_date)}</td><td>{formatDate(inv.due_date)}</td>
              <td className="num">{formatMoney(inv.total_amount, inv.currency)}</td>
              <td><StatusBadge status={inv.status} /></td>
            </tr>
          ))}
          {!list.loading && list.items.length === 0 && <tr><td colSpan="7" className="muted">No invoices found.</td></tr>}
        </tbody>
      </table>
      <Pagination page={list.page} totalPages={list.totalPages} onChange={list.setPage} />
    </div>
  );
}
