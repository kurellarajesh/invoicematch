import { useCallback, useEffect, useState } from "react";
import { api, errorMessage } from "../api/client";
import Alert from "../components/Alert";
import { useAuth } from "../auth/AuthContext";
import { formatDate } from "../utils/format";

const ROLES = [
  ["ADMIN", "Administrator"], ["AP_CLERK", "AP Clerk"], ["APPROVER", "Approver"], ["VIEWER", "Viewer"],
];

function UserRow({ user, isMe, onSaved, onError }) {
  const [role, setRole] = useState(user.role);
  const [active, setActive] = useState(user.is_active);
  const dirty = role !== user.role || active !== user.is_active;

  async function save() {
    onError("");
    try {
      await api.patch(`/users/${user.id}/role/`, { role, is_active: active });
      onSaved(`Updated ${user.email}.`);
    } catch (e) {
      onError(errorMessage(e));
      setRole(user.role); setActive(user.is_active);
    }
  }

  return (
    <tr>
      <td>{user.email}{isMe && <span className="muted"> (you)</span>}</td>
      <td>{user.full_name}</td>
      <td>{formatDate(user.date_joined)}</td>
      <td>
        <select aria-label={`Role for ${user.email}`} value={role} onChange={(e) => setRole(e.target.value)}>
          {ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </td>
      <td><label><input type="checkbox" aria-label={`Active ${user.email}`} checked={active} onChange={(e) => setActive(e.target.checked)} /> Active</label></td>
      <td><button className="small" disabled={!dirty} onClick={save}>Save</button></td>
    </tr>
  );
}

export default function AdminUsers() {
  const { user: me } = useAuth();
  const [users, setUsers] = useState(null);
  const [search, setSearch] = useState("");
  const [role, setRole] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const load = useCallback(() => {
    api.get("/users/", { params: { search: search || undefined, role: role || undefined } })
      .then(({ data }) => setUsers(data))
      .catch((e) => setError(errorMessage(e)));
  }, [search, role]);

  useEffect(() => { load(); }, [load]);

  return (
    <div>
      <h1>Users and roles</h1>
      <p className="muted">New accounts start as Viewers. Promote people here. You cannot remove your own admin role, and the last active administrator is protected.</p>
      <Alert kind="success">{notice}</Alert>
      <Alert>{error}</Alert>
      <div className="filters">
        <input aria-label="Search users" placeholder="Search name or email" value={search} onChange={(e) => setSearch(e.target.value)} />
        <select aria-label="Role filter" value={role} onChange={(e) => setRole(e.target.value)}>
          <option value="">All roles</option>
          {ROLES.map(([value, label]) => <option key={value} value={value}>{label}</option>)}
        </select>
      </div>
      <table>
        <thead><tr><th>Email</th><th>Name</th><th>Joined</th><th>Role</th><th>Status</th><th /></tr></thead>
        <tbody>
          {users?.map((u) => (
            <UserRow key={`${u.id}-${u.role}-${u.date_joined}`} user={u} isMe={u.id === me.id} onError={setError}
              onSaved={(msg) => { setNotice(msg); load(); }} />
          ))}
          {users && users.length === 0 && <tr><td colSpan="6" className="muted">No users found.</td></tr>}
        </tbody>
      </table>
    </div>
  );
}
