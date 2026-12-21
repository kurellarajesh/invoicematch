import { useEffect, useState } from "react";
import { api, errorMessage } from "../api/client";
import Alert from "../components/Alert";
import StatusBadge from "../components/StatusBadge";
import { useAuth } from "../auth/AuthContext";
import { formatDateTime, formatMoney, STATUS_LABELS } from "../utils/format";

export default function Dashboard() {
  const { user } = useAuth();
  const [data, setData] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/dashboard/").then(({ data }) => setData(data)).catch((e) => setError(errorMessage(e)));
  }, []);

  if (error) return <Alert>{error}</Alert>;
  if (!data) return <p className="muted">Loading dashboard...</p>;

  const { invoices, exceptions, vendors, approvals, purchase_orders: pos } = data;
  return (
    <div>
      <h1>Welcome, {user.first_name}</h1>

      <div className="stats">
        <div className="stat"><div className="n">{invoices.total}</div><div className="l">Total invoices</div></div>
        <div className="stat"><div className="n">{exceptions.open}</div><div className="l">Open exceptions</div></div>
        <div className="stat"><div className="n">{approvals.awaiting_me}</div><div className="l">Awaiting my approval</div></div>
        <div className="stat"><div className="n">{vendors.active}</div><div className="l">Active vendors</div></div>
      </div>

      <h2>Invoices by status</h2>
      <table>
        <thead><tr><th>Status</th><th className="num">Count</th><th className="num">Value</th></tr></thead>
        <tbody>
          {Object.keys(invoices.by_status).map((status) => (
            <tr key={status}>
              <td><StatusBadge status={status} /></td>
              <td className="num">{invoices.by_status[status]}</td>
              <td className="num">{formatMoney(invoices.amount_by_status[status])}</td>
            </tr>
          ))}
        </tbody>
      </table>

      <div className="grid2">
        <div>
          <h2>Purchase orders</h2>
          <table>
            <tbody>
              {Object.entries(pos.by_status).map(([status, count]) => (
                <tr key={status}><td>{STATUS_LABELS[status] || status}</td><td className="num">{count}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
        <div>
          <h2>Top vendors (approved value)</h2>
          {data.top_vendors.length === 0 ? (
            <p className="muted">No approved invoices yet.</p>
          ) : (
            <table>
              <tbody>
                {data.top_vendors.map((v) => (
                  <tr key={v.vendor}><td>{v.vendor}</td><td className="num">{formatMoney(v.amount)}</td></tr>
                ))}
              </tbody>
            </table>
          )}
        </div>
      </div>

      <h2>Recent activity</h2>
      {data.recent_activity.length === 0 ? (
        <p className="muted">Nothing has happened yet.</p>
      ) : (
        <table>
          <thead><tr><th>When</th><th>Who</th><th>What</th></tr></thead>
          <tbody>
            {data.recent_activity.map((a) => (
              <tr key={a.id}><td>{formatDateTime(a.created_at)}</td><td>{a.actor_email || "system"}</td><td>{a.summary}</td></tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
