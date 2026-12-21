import { useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api, errorMessage, fieldErrors } from "../api/client";
import Alert from "../components/Alert";
import FormField from "../components/FormField";

const EMPTY = { email: "", first_name: "", last_name: "", phone: "", password: "", confirm: "" };

export default function Register() {
  const navigate = useNavigate();
  const [form, setForm] = useState(EMPTY);
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (form.password !== form.confirm) {
      setErrors({ confirm: "Passwords do not match." });
      return;
    }
    setErrors({});
    setBusy(true);
    try {
      const { confirm, ...payload } = form;
      await api.post("/auth/register/", payload);
      navigate("/login", { replace: true, state: { notice: "Account created. You can sign in now." } });
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors(fields);
      if (!Object.keys(fields).length) setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-wrap">
      <form className="card auth-card" onSubmit={submit}>
        <h1>Create your account</h1>
        <Alert>{error}</Alert>
        <FormField label="Email" name="email" type="email" required value={form.email} onChange={set} error={errors.email} />
        <div className="grid2">
          <FormField label="First name" name="first_name" required value={form.first_name} onChange={set} error={errors.first_name} />
          <FormField label="Last name" name="last_name" value={form.last_name} onChange={set} error={errors.last_name} />
        </div>
        <FormField label="Phone (optional)" name="phone" value={form.phone} onChange={set} error={errors.phone} />
        <FormField label="Password" name="password" type="password" autoComplete="new-password" required value={form.password} onChange={set} error={errors.password} hint="At least 8 characters; not too common or all numbers." />
        <FormField label="Confirm password" name="confirm" type="password" autoComplete="new-password" required value={form.confirm} onChange={set} error={errors.confirm} />
        <button type="submit" disabled={busy}>{busy ? "Creating..." : "Create account"}</button>
        <div className="links"><span className="muted">New accounts start as read-only Viewers.</span><Link to="/login">Sign in</Link></div>
      </form>
    </div>
  );
}
