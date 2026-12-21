import { useState } from "react";
import { Link, useLocation, useNavigate } from "react-router-dom";
import { errorMessage } from "../api/client";
import Alert from "../components/Alert";
import FormField from "../components/FormField";
import { useAuth } from "../auth/AuthContext";

export default function Login() {
  const { login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [form, setForm] = useState({ email: "", password: "" });
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const notice = location.state?.notice;

  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    setBusy(true);
    try {
      await login(form.email.trim(), form.password);
      navigate(location.state?.from?.pathname || "/", { replace: true });
    } catch (err) {
      setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-wrap">
      <form className="card auth-card" onSubmit={submit}>
        <h1>Sign in to InvoiceMatch</h1>
        <Alert kind="success">{notice}</Alert>
        <Alert>{error}</Alert>
        <FormField label="Email" name="email" type="email" autoComplete="username" required value={form.email} onChange={set} />
        <FormField label="Password" name="password" type="password" autoComplete="current-password" required value={form.password} onChange={set} />
        <button type="submit" disabled={busy}>{busy ? "Signing in..." : "Sign in"}</button>
        <div className="links">
          <Link to="/forgot-password">Forgot password?</Link>
          <Link to="/register">Create account</Link>
        </div>
        <div className="links"><Link to="/about">About InvoiceMatch</Link></div>
      </form>
    </div>
  );
}
