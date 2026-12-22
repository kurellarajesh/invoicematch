import { useState } from "react";
import { Link } from "react-router-dom";
import Alert from "../components/Alert";
import Pagination from "../components/Pagination";
import { usePaginated } from "../hooks/usePaginated";
import { formatDateTime } from "../utils/format";

const TYPES = ["invoice", "purchase_order", "vendor", "user", "matching_rule"];

export default function AdminAudit() {
  const [entityType, setEntityType] = useState("");
  const [action, setAction] = useState("");
  const list = usePaginated("/audit-logs/", { entity_type: entityType, action });

  return (
    <div>
      <h1>Audit log</h1>
      <p className="muted">An append-only record of who did what. Newest first.</p>
      <Alert>{list.error}</Alert>
      <div className="filters">
        <select aria-label="Entity filter" value={entityType} onChange={(e) => setEntityType(e.target.value)}>
          <option value="">All entities</option>
          {TYPES.map((t) => <option key={t} value={t}>{t}</option>)}
        </select>
        <input aria-label="Action filter" placeholder="Action, e.g. invoice.matched" value={action} onChange={(e) => setAction(e.target.value.trim())} />
      </div>
      <table>
        <thead><tr><th>When</th><th>Who</th><th>Action</th><th>Summary</th></tr></thead>
        <tbody>
          {list.items.map((a) => (
            <tr key={a.id}>
              <td>{formatDateTime(a.created_at)}</td><td>{a.actor_email || "system"}</td><td><code>{a.action}</code></td>
              <td>{a.entity_type === "invoice" ? <Link to={`/invoices/${a.entity_id}`}>{a.summary}</Link> : a.summary}</td>
            </tr>
          ))}
          {!list.loading && list.items.length === 0 && <tr><td colSpan="4" className="muted">No entries found.</td></tr>}
        </tbody>
      </table>
      <Pagination page={list.page} totalPages={list.totalPages} onChange={list.setPage} />
    </div>
  );
}
