import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, errorMessage, fieldErrors } from "../api/client";
import Alert from "../components/Alert";
import FormField from "../components/FormField";
import { formatMoney } from "../utils/format";

const blankLine = () => ({ description: "", unit: "EA", quantity: "", unit_price: "" });

export default function PurchaseOrderNew() {
  const navigate = useNavigate();
  const [vendors, setVendors] = useState([]);
  const [form, setForm] = useState({ vendor: "", expected_date: "", notes: "" });
  const [lines, setLines] = useState([blankLine()]);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/vendors/", { params: { is_active: true, page_size: 100 } })
      .then(({ data }) => setVendors(data.results))
      .catch((e) => setError(errorMessage(e)));
  }, []);

  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });
  const setLine = (i, field, value) => setLines(lines.map((l, idx) => (idx === i ? { ...l, [field]: value } : l)));
  const total = lines.reduce((sum, l) => sum + (Number(l.quantity) || 0) * (Number(l.unit_price) || 0), 0);

  async function submit(e) {
    e.preventDefault();
    setErrors({}); setError(""); setBusy(true);
    const payload = { vendor: Number(form.vendor), notes: form.notes, lines };
    if (form.expected_date) payload.expected_date = form.expected_date;
    try {
      const { data } = await api.post("/purchase-orders/", payload);
      navigate(`/purchase-orders/${data.id}`);
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors(fields);
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} style={{ maxWidth: 900 }}>
      <h1>New purchase order</h1>
      <Alert>{error}</Alert>
      <div className="card">
        <div className="grid2">
          <FormField label="Vendor" name="vendor" error={errors.vendor}>
            <select id="vendor" name="vendor" required value={form.vendor} onChange={set}>
              <option value="">Select a vendor</option>
              {vendors.map((v) => <option key={v.id} value={v.id}>{v.code} - {v.name}</option>)}
            </select>
          </FormField>
          <FormField label="Expected delivery" name="expected_date" type="date" value={form.expected_date} onChange={set} error={errors.expected_date} />
        </div>
        <FormField label="Notes" name="notes">
          <textarea id="notes" name="notes" rows="2" value={form.notes} onChange={set} />
        </FormField>
      </div>

      <h2>Line items</h2>
      <table>
        <thead><tr><th>Description</th><th>Unit</th><th className="num">Quantity</th><th className="num">Unit price</th><th className="num">Total</th><th /></tr></thead>
        <tbody>
          {lines.map((l, i) => (
            <tr key={i}>
              <td><input aria-label={`Description ${i + 1}`} required value={l.description} onChange={(e) => setLine(i, "description", e.target.value)} /></td>
              <td><input aria-label={`Unit ${i + 1}`} size="4" value={l.unit} onChange={(e) => setLine(i, "unit", e.target.value)} /></td>
              <td><input aria-label={`Quantity ${i + 1}`} type="number" step="0.001" min="0.001" required value={l.quantity} onChange={(e) => setLine(i, "quantity", e.target.value)} /></td>
              <td><input aria-label={`Unit price ${i + 1}`} type="number" step="0.01" min="0" required value={l.unit_price} onChange={(e) => setLine(i, "unit_price", e.target.value)} /></td>
              <td className="num">{formatMoney((Number(l.quantity) || 0) * (Number(l.unit_price) || 0))}</td>
              <td>{lines.length > 1 && <button type="button" className="secondary small" onClick={() => setLines(lines.filter((_, idx) => idx !== i))}>Remove</button>}</td>
            </tr>
          ))}
        </tbody>
        <tfoot><tr><td colSpan="4" className="num"><strong>Total</strong></td><td className="num"><strong>{formatMoney(total)}</strong></td><td /></tr></tfoot>
      </table>
      <div className="row" style={{ marginTop: ".9rem" }}>
        <button type="button" className="secondary" onClick={() => setLines([...lines, blankLine()])}>Add line</button>
        <button type="submit" disabled={busy}>{busy ? "Saving..." : "Create draft purchase order"}</button>
        <Link to="/purchase-orders">Cancel</Link>
      </div>
    </form>
  );
}
