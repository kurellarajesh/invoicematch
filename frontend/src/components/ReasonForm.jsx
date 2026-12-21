import { useState } from "react";

/** Small inline form that collects a mandatory written reason or note. */
export default function ReasonForm({ label, submitLabel, danger = false, onSubmit, onCancel }) {
  const [text, setText] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(e) {
    e.preventDefault();
    setBusy(true);
    try {
      await onSubmit(text.trim());
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <div className="field">
        <label htmlFor="reason">{label}</label>
        <textarea id="reason" rows="2" required value={text} onChange={(e) => setText(e.target.value)} />
      </div>
      <div className="row">
        <button type="submit" className={danger ? "danger" : ""} disabled={busy || !text.trim()}>{submitLabel}</button>
        <button type="button" className="secondary" onClick={onCancel}>Cancel</button>
      </div>
    </form>
  );
}
