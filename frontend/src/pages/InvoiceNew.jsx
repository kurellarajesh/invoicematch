import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, errorMessage, fieldErrors } from "../api/client";
import Alert from "../components/Alert";
import FormField from "../components/FormField";

const BILLABLE = ["ISSUED", "PARTIALLY_RECEIVED", "FULLY_RECEIVED"];
const today = () => new Date().toISOString().slice(0, 10);

export default function InvoiceNew() {
  const navigate = useNavigate();
  const [pos, setPos] = useState([]);
  const [po, setPo] = useState(null);
  const [form, setForm] = useState({ invoice_number: "", purchase_order: "", invoice_date: today(), due_date: "", tax_amount: "0", notes: "" });
  const [lines, setLines] = useState({}); // po line id -> { quantity, unit_price }
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/purchase-orders/", { params: { page_size: 100 } })
      .then(({ data }) => setPos(data.results.filter((p) => BILLABLE.includes(p.status))))
      .catch((e) => setError(errorMessage(e)));
  }, []);

  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function choosePo(e) {
    const id = e.target.value;
    setForm({ ...form, purchase_order: id });
    setPo(null); setLines({});
    if (!id) return;
    try {
      const { data } = await api.get(`/purchase-orders/${id}/`);
      setPo(data);
      // Prefill each line's price from the PO; the clerk types the quantity actually billed.
      setLines(Object.fromEntries(data.lines.map((l) => [l.id, { quantity: "", unit_price: l.unit_price }])));
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  const setLine = (id, field, value) => setLines({ ...lines, [id]: { ...lines[id], [field]: value } });

  async function submit(e) {
    e.preventDefault();
    setErrors({}); setError("");
    const billed = Object.entries(lines).filter(([, l]) => Number(l.quantity) > 0);
    if (billed.length === 0) {
      setError("Enter the billed quantity for at least one line.");
      return;
    }
    const payload = {
      invoice_number: form.invoice_number, purchase_order: Number(form.purchase_order), invoice_date: form.invoice_date,
      tax_amount: form.tax_amount || "0", notes: form.notes,
      lines: billed.map(([id, l]) => ({ po_line: Number(id), quantity: l.quantity, unit_price: l.unit_price })),
    };
    if (form.due_date) payload.due_date = form.due_date;
    setBusy(true);
    try {
      const { data } = await api.post("/invoices/", payload);
      navigate(`/invoices/${data.id}`);
    } catch (err) {
      setErrors(fieldErrors(err));
      setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <form onSubmit={submit} style={{ maxWidth: 900 }}>
      <h1>Submit invoice</h1>
      <Alert>{error}</Alert>
      <div className="card">
        <div className="grid2">
          <FormField label="Invoice number" name="invoice_number" required value={form.invoice_number} onChange={set} error={errors.invoice_number} hint="As printed on the vendor's invoice." />
          <FormField label="Purchase order" name="purchase_order" error={errors.purchase_order}>
            <select id="purchase_order" name="purchase_order" required value={form.purchase_order} onChange={choosePo}>
              <option value="">Select a purchase order</option>
              {pos.map((p) => <option key={p.id} value={p.id}>{p.po_number} - {p.vendor_name}</option>)}
            </select>
          </FormField>
          <FormField label="Invoice date" name="invoice_date" type="date" required max={today()} value={form.invoice_date} onChange={set} error={errors.invoice_date} />
          <FormField label="Due date" name="due_date" type="date" value={form.due_date} onChange={set} error={errors.due_date} hint="Leave empty to use the vendor's payment terms." />
          <FormField label="Tax amount" name="tax_amount" type="number" step="0.01" min="0" value={form.tax_amount} onChange={set} error={errors.tax_amount} />
        </div>
      </div>

      {po && (
        <>
          <h2>Billed lines</h2>
          <p className="muted">Enter the quantity the vendor billed. Leave a line empty if it is not on this invoice.</p>
          <table>
            <thead><tr><th>#</th><th>Description</th><th className="num">Ordered</th><th className="num">Received</th><th className="num">Billed qty</th><th className="num">Billed unit price</th></tr></thead>
            <tbody>
              {po.lines.map((l) => (
                <tr key={l.id}>
                  <td>{l.line_number}</td><td>{l.description}</td>
                  <td className="num">{Number(l.quantity)}</td><td className="num">{Number(l.received_quantity)}</td>
                  <td className="num"><input aria-label={`Billed quantity line ${l.line_number}`} type="number" step="0.001" min="0" value={lines[l.id]?.quantity ?? ""} onChange={(e) => setLine(l.id, "quantity", e.target.value)} style={{ width: 90 }} /></td>
                  <td className="num"><input aria-label={`Billed price line ${l.line_number}`} type="number" step="0.01" min="0" value={lines[l.id]?.unit_price ?? ""} onChange={(e) => setLine(l.id, "unit_price", e.target.value)} style={{ width: 100 }} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
      <div className="row" style={{ marginTop: "1rem" }}>
        <button type="submit" disabled={busy || !po}>{busy ? "Submitting..." : "Submit invoice"}</button>
        <Link to="/invoices">Cancel</Link>
      </div>
    </form>
  );
}
