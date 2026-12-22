import { useEffect, useState } from "react";
import { api, errorMessage, fieldErrors } from "../api/client";
import Alert from "../components/Alert";
import FormField from "../components/FormField";

export default function AdminRules() {
  const [form, setForm] = useState(null);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    api.get("/matching-rules/").then(({ data }) => setForm(data)).catch((e) => setError(errorMessage(e)));
  }, []);

  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setErrors({}); setError(""); setNotice(""); setBusy(true);
    try {
      const { data } = await api.patch("/matching-rules/", {
        quantity_tolerance_pct: form.quantity_tolerance_pct,
        price_tolerance_pct: form.price_tolerance_pct,
        second_approval_threshold: form.second_approval_threshold,
      });
      setForm(data);
      setNotice("Rules saved. They apply the next time an invoice is matched or sent for approval.");
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors(fields);
      if (!Object.keys(fields).length) setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  if (!form) return error ? <Alert>{error}</Alert> : <p className="muted">Loading...</p>;

  return (
    <form onSubmit={submit} style={{ maxWidth: 560 }}>
      <h1>Matching and approval rules</h1>
      <Alert kind="success">{notice}</Alert>
      <Alert>{error}</Alert>
      <div className="card">
        <FormField label="Price tolerance (%)" name="price_tolerance_pct" type="number" step="0.01" min="0" max="100" value={form.price_tolerance_pct} onChange={set} error={errors.price_tolerance_pct}
          hint="How far an invoiced unit price may differ from the PO price before it is flagged." />
        <FormField label="Quantity tolerance (%)" name="quantity_tolerance_pct" type="number" step="0.01" min="0" max="100" value={form.quantity_tolerance_pct} onChange={set} error={errors.quantity_tolerance_pct}
          hint="How far billed quantity may exceed the received or ordered quantity." />
        <FormField label="Second approval above (amount)" name="second_approval_threshold" type="number" step="0.01" min="0" value={form.second_approval_threshold} onChange={set} error={errors.second_approval_threshold}
          hint="Invoices with a total above this need a second approval from a different administrator." />
        <button type="submit" disabled={busy}>{busy ? "Saving..." : "Save rules"}</button>
      </div>
    </form>
  );
}
