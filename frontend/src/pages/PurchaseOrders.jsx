import { useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../components/Alert";
import Pagination from "../components/Pagination";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../auth/AuthContext";
import { usePaginated } from "../hooks/usePaginated";
import { formatDate, formatMoney, STATUS_LABELS } from "../utils/format";

const STATUSES = ["DRAFT", "ISSUED", "PARTIALLY_RECEIVED", "FULLY_RECEIVED", "CANCELLED"];

export default function PurchaseOrders() {
  const { hasRole } = useAuth();
  const [search, setSearch] = useState("");
  const [status, setStatus] = useState("");
  const list = usePaginated("/purchase-orders/", { search, status });

  return (
    <div>
      <div className="row spread">
        <h1>Purchase orders</h1>
        {hasRole("ADMIN", "AP_CLERK") && <Link className="btn" to="/purchase-orders/new">New purchase order</Link>}
      </div>
      <Alert>{list.error}</Alert>
      <div className="filters">
        <input aria-label="Search purchase orders" placeholder="Search PO number or vendor" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Status filter" value={status} onChange={(e) => setStatus(e.target.value)}>
          <option value="">All statuses</option>
          {STATUSES.map((s) => <option key={s} value={s}>{STATUS_LABELS[s]}</option>)}
        </select>
      </div>
      <table>
        <thead><tr><th>PO number</th><th>Vendor</th><th>Order date</th><th className="num">Total</th><th>Status</th></tr></thead>
        <tbody>
          {list.items.map((po) => (
            <tr key={po.id}>
              <td><Link to={`/purchase-orders/${po.id}`}>{po.po_number}</Link></td>
              <td>{po.vendor_name}</td><td>{formatDate(po.order_date)}</td>
              <td className="num">{formatMoney(po.total_amount, po.currency)}</td>
              <td><StatusBadge status={po.status} /></td>
            </tr>
          ))}
          {!list.loading && list.items.length === 0 && <tr><td colSpan="5" className="muted">No purchase orders found.</td></tr>}
        </tbody>
      </table>
      <Pagination page={list.page} totalPages={list.totalPages} onChange={list.setPage} />
    </div>
  );
}
