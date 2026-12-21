import { useState } from "react";
import { api, errorMessage, fieldErrors } from "../api/client";
import Alert from "../components/Alert";
import FormField from "../components/FormField";
import Pagination from "../components/Pagination";
import { useAuth } from "../auth/AuthContext";
import { usePaginated } from "../hooks/usePaginated";

const EMPTY = { name: "", code: "", email: "", phone: "", tax_id: "", address: "", payment_terms_days: 30 };

function VendorForm({ vendor, onSaved, onCancel }) {
  const [form, setForm] = useState(vendor ? { ...EMPTY, ...vendor } : EMPTY);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setErrors({}); setError(""); setBusy(true);
    const payload = { name: form.name, code: form.code, email: form.email, phone: form.phone, tax_id: form.tax_id, address: form.address, payment_terms_days: Number(form.payment_terms_days) };
    try {
      if (vendor) await api.patch(`/vendors/${vendor.id}/`, payload);
      else await api.post("/vendors/", payload);
      onSaved();
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors(fields);
      if (!Object.keys(fields).length) setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit} aria-label={vendor ? "Edit vendor" : "New vendor"}>
      <h2 style={{ marginTop: 0 }}>{vendor ? `Edit ${vendor.code}` : "New vendor"}</h2>
      <Alert>{error}</Alert>
      <div className="grid2">
        <FormField label="Name" name="name" required value={form.name} onChange={set} error={errors.name} />
        <FormField label="Code" name="code" required value={form.code} onChange={set} error={errors.code} hint="2-20 letters, digits or hyphens. Must be unique." />
        <FormField label="Email" name="email" type="email" value={form.email} onChange={set} error={errors.email} />
        <FormField label="Phone" name="phone" value={form.phone} onChange={set} error={errors.phone} />
        <FormField label="Tax ID (GSTIN)" name="tax_id" value={form.tax_id} onChange={set} error={errors.tax_id} />
        <FormField label="Payment terms (days)" name="payment_terms_days" type="number" min="0" value={form.payment_terms_days} onChange={set} error={errors.payment_terms_days} />
      </div>
      <FormField label="Address" name="address" error={errors.address}>
        <textarea id="address" name="address" rows="2" value={form.address} onChange={set} />
      </FormField>
      <div className="row">
        <button type="submit" disabled={busy}>{busy ? "Saving..." : "Save vendor"}</button>
        <button type="button" className="secondary" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}

export default function Vendors() {
  const { hasRole } = useAuth();
  const canWrite = hasRole("ADMIN", "AP_CLERK");
  const [search, setSearch] = useState("");
  const [active, setActive] = useState("true");
  const [editing, setEditing] = useState(null); // null | "new" | vendor object
  const [error, setError] = useState("");
  const list = usePaginated("/vendors/", { search, is_active: active });

  async function deactivate(vendor) {
    if (!window.confirm(`Deactivate ${vendor.name}? Existing invoices keep their reference to it.`)) return;
    try {
      await api.delete(`/vendors/${vendor.id}/`);
      list.reload();
    } catch (err) {
      setError(errorMessage(err));
    }
  }

  return (
    <div>
      <div className="row spread">
        <h1>Vendors</h1>
        {canWrite && !editing && <button onClick={() => setEditing("new")}>New vendor</button>}
      </div>
      <Alert>{error || list.error}</Alert>
      {editing && (
        <VendorForm
          vendor={editing === "new" ? null : editing}
          onCancel={() => setEditing(null)}
          onSaved={() => { setEditing(null); list.reload(); }}
        />
      )}
      <div className="filters">
        <input aria-label="Search vendors" placeholder="Search name, code or tax ID" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Status filter" value={active} onChange={(e) => setActive(e.target.value)}>
          <option value="true">Active</option>
          <option value="false">Inactive</option>
          <option value="">All</option>
        </select>
      </div>
      <table>
        <thead><tr><th>Code</th><th>Name</th><th>Email</th><th>Tax ID</th><th className="num">Terms</th><th>Status</th>{canWrite && <th />}</tr></thead>
        <tbody>
          {list.items.map((v) => (
            <tr key={v.id}>
              <td>{v.code}</td><td>{v.name}</td><td>{v.email || "-"}</td><td>{v.tax_id || "-"}</td>
              <td className="num">{v.payment_terms_days}d</td>
              <td><span className={`badge ${v.is_active ? "ok" : ""}`}>{v.is_active ? "Active" : "Inactive"}</span></td>
              {canWrite && (
                <td className="row">
                  <button className="secondary small" onClick={() => setEditing(v)}>Edit</button>
                  {v.is_active && <button className="danger small" onClick={() => deactivate(v)}>Deactivate</button>}
                </td>
              )}
            </tr>
          ))}
          {!list.loading && list.items.length === 0 && <tr><td colSpan={canWrite ? 7 : 6} className="muted">No vendors found.</td></tr>}
        </tbody>
      </table>
      <Pagination page={list.page} totalPages={list.totalPages} onChange={list.setPage} />
    </div>
  );
}
