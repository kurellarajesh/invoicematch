import { useState } from "react";
import { Link } from "react-router-dom";
import { api, errorMessage, IMPORT_URL } from "../api/client";
import Alert from "../components/Alert";
import StatusBadge from "../components/StatusBadge";

const TEMPLATE = [
  "invoice_number,purchase_order_id,invoice_date,due_date,tax_amount,po_line_id,quantity,unit_price,description",
  "INV-2001,1,2026-03-05,,0,1,100,55.50,Steel rods",
  "INV-2001,1,2026-03-05,,0,2,40,380.00,Cement bags",
].join("\n");

export default function ImportInvoices() {
  const [file, setFile] = useState(null);
  const [autoMatch, setAutoMatch] = useState(true);
  const [report, setReport] = useState(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setError(""); setReport(null); setBusy(true);
    const data = new FormData();
    data.append("file", file);
    try {
      // The import service is a separate FastAPI app; it verifies the same JWT that Django issued.
      const res = await api.post(`${IMPORT_URL}/v1/imports/invoices`, data, { baseURL: "", params: { auto_match: autoMatch } });
      setReport(res.data);
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div style={{ maxWidth: 900 }}>
      <h1>Bulk import invoices</h1>
      <p className="muted">
        Upload a CSV with one row per invoice line. Rows with the same invoice number form one invoice. An invalid row fails only
        its own invoice. <a href={`data:text/csv;charset=utf-8,${encodeURIComponent(TEMPLATE)}`} download="invoice-import-template.csv">Download a template</a>.
      </p>
      <form className="card" onSubmit={submit}>
        <Alert>{error}</Alert>
        <div className="field">
          <label htmlFor="file">CSV file</label>
          <input id="file" type="file" accept=".csv,text/csv" onChange={(e) => setFile(e.target.files[0] || null)} />
        </div>
        <div className="field">
          <label><input type="checkbox" checked={autoMatch} onChange={(e) => setAutoMatch(e.target.checked)} /> Run three-way matching on each imported invoice</label>
        </div>
        <button type="submit" disabled={busy || !file}>{busy ? "Importing..." : "Import"}</button>
      </form>

      {report && (
        <>
          <Alert kind={report.failed ? "info" : "success"}>
            {report.created} of {report.total_invoices} invoice(s) created{report.failed ? `, ${report.failed} failed` : ""}.
          </Alert>
          <table>
            <thead><tr><th>Invoice</th><th>Result</th><th>Matching</th><th>Notes</th></tr></thead>
            <tbody>
              {report.results.map((r) => (
                <tr key={r.invoice_number}>
                  <td>{r.invoice_id ? <Link to={`/invoices/${r.invoice_id}`}>{r.invoice_number}</Link> : r.invoice_number}</td>
                  <td><span className={`badge ${r.status === "created" ? "ok" : "bad"}`}>{r.status}</span></td>
                  <td>{r.match_status ? <StatusBadge status={r.match_status} /> : "-"}</td>
                  <td>{r.errors.map((m) => <div key={m}>{m}</div>)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </>
      )}
    </div>
  );
}
