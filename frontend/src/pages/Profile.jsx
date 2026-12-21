import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { api, errorMessage, fieldErrors } from "../api/client";
import Alert from "../components/Alert";
import FormField from "../components/FormField";
import { useAuth } from "../auth/AuthContext";
import { formatDate } from "../utils/format";

function ProfileForm() {
  const { user, refreshUser } = useAuth();
  const [form, setForm] = useState({ first_name: user.first_name, last_name: user.last_name, phone: user.phone || "" });
  const [errors, setErrors] = useState({});
  const [message, setMessage] = useState("");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setMessage(""); setError(""); setErrors({}); setBusy(true);
    try {
      await api.patch("/auth/me/", form);
      await refreshUser();
      setMessage("Profile updated.");
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors(fields);
      if (!Object.keys(fields).length) setError(errorMessage(err));
    } finally {
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2 style={{ marginTop: 0 }}>Profile</h2>
      <Alert kind="success">{message}</Alert>
      <Alert>{error}</Alert>
      <div className="grid2">
        <FormField label="Email" name="email" value={user.email} readOnly hint="Your email is your login and cannot be changed here." />
        <FormField label="Role" name="role" value={user.role} readOnly hint="Roles are assigned by an administrator." />
        <FormField label="First name" name="first_name" required value={form.first_name} onChange={set} error={errors.first_name} />
        <FormField label="Last name" name="last_name" value={form.last_name} onChange={set} error={errors.last_name} />
        <FormField label="Phone" name="phone" value={form.phone} onChange={set} error={errors.phone} />
        <FormField label="Member since" name="since" value={formatDate(user.date_joined)} readOnly />
      </div>
      <button type="submit" disabled={busy}>{busy ? "Saving..." : "Save profile"}</button>
    </form>
  );
}

function ChangePasswordForm() {
  const { logout } = useAuth();
  const navigate = useNavigate();
  const [form, setForm] = useState({ current_password: "", new_password: "", confirm: "" });
  const [errors, setErrors] = useState({});
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (e) => setForm({ ...form, [e.target.name]: e.target.value });

  async function submit(e) {
    e.preventDefault();
    setError("");
    if (form.new_password !== form.confirm) {
      setErrors({ confirm: "Passwords do not match." });
      return;
    }
    setErrors({}); setBusy(true);
    try {
      await api.post("/auth/change-password/", { current_password: form.current_password, new_password: form.new_password });
      // The server ends every session of this user after a password change, so sign in again.
      await logout();
      navigate("/login", { replace: true, state: { notice: "Password changed. Please sign in again." } });
    } catch (err) {
      const fields = fieldErrors(err);
      setErrors(fields);
      if (!Object.keys(fields).length) setError(errorMessage(err));
      setBusy(false);
    }
  }

  return (
    <form className="card" onSubmit={submit}>
      <h2 style={{ marginTop: 0 }}>Change password</h2>
      <Alert>{error}</Alert>
      <FormField label="Current password" name="current_password" type="password" autoComplete="current-password" required value={form.current_password} onChange={set} error={errors.current_password} />
      <FormField label="New password" name="new_password" type="password" autoComplete="new-password" required value={form.new_password} onChange={set} error={errors.new_password} />
      <FormField label="Confirm new password" name="confirm" type="password" autoComplete="new-password" required value={form.confirm} onChange={set} error={errors.confirm} hint="You will be signed out everywhere after changing your password." />
      <button type="submit" disabled={busy}>{busy ? "Changing..." : "Change password"}</button>
    </form>
  );
}

export default function Profile() {
  return (
    <div style={{ maxWidth: 760 }}>
      <h1>My profile</h1>
      <ProfileForm />
      <ChangePasswordForm />
    </div>
  );
}
