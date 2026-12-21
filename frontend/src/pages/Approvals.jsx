import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage } from "../api/client";
import Alert from "../components/Alert";
import { formatDate, formatMoney } from "../utils/format";

export default function Approvals() {
  const [items, setItems] = useState(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/approvals/queue/").then(({ data }) => setItems(data)).catch((e) => setError(errorMessage(e)));
  }, []);

  return (
    <div>
      <h1>My approval queue</h1>
      <p className="muted">Invoices waiting for your decision. You never see invoices you submitted yourself, or a level you already approved.</p>
      <Alert>{error}</Alert>
      {items && (
        <table>
          <thead><tr><th>Invoice</th><th>Vendor</th><th>Date</th><th className="num">Total</th><th>Level</th><th /></tr></thead>
          <tbody>
            {items.map((a) => (
              <tr key={a.id}>
                <td>{a.invoice_number}</td><td>{a.vendor_name}</td><td>{formatDate(a.invoice_date)}</td>
                <td className="num">{formatMoney(a.total_amount)}</td><td>Level {a.level}</td>
                <td><Link to={`/invoices/${a.invoice}`}>Review</Link></td>
              </tr>
            ))}
            {items.length === 0 && <tr><td colSpan="6" className="muted">Nothing is waiting for you.</td></tr>}
          </tbody>
        </table>
      )}
    </div>
  );
}
