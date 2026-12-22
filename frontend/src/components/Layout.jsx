import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import ChatWidget from "./ChatWidget";

// Only pages that exist are listed. `roles` limits who sees the link (the API enforces access as well).
export const NAV_ITEMS = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/vendors", label: "Vendors" },
  { to: "/purchase-orders", label: "Purchase orders" },
  { to: "/invoices", label: "Invoices" },
  { to: "/exceptions", label: "Exceptions" },
  { to: "/approvals", label: "My approvals", roles: ["APPROVER", "ADMIN"] },
  { to: "/import", label: "Import invoices", roles: ["ADMIN", "AP_CLERK"] },
  { to: "/admin/users", label: "Users", roles: ["ADMIN"] },
  { to: "/admin/rules", label: "Rules", roles: ["ADMIN"] },
  { to: "/admin/audit", label: "Audit log", roles: ["ADMIN"] },
  { to: "/profile", label: "My profile" },
  { to: "/about", label: "About" },
];

export default function Layout() {
  const { user, logout, hasRole } = useAuth();
  const navigate = useNavigate();

  async function signOut() {
    await logout();
    navigate("/login", { replace: true });
  }

  return (
    <div className="layout">
      <nav className="sidebar" aria-label="Main">
        <div className="brand">InvoiceMatch</div>
        {NAV_ITEMS.filter((item) => !item.roles || hasRole(...item.roles)).map((item) => (
          <NavLink key={item.to} to={item.to} end={item.end} className={({ isActive }) => (isActive ? "active" : "")}>
            {item.label}
          </NavLink>
        ))}
        <div className="spacer" />
        <div className="who">{user.email}<br />{user.role}</div>
        <button className="secondary small" onClick={signOut}>Sign out</button>
      </nav>
      <main className="main"><Outlet /></main>
      <ChatWidget />
    </div>
  );
}

/** Wrapper for pages that are public but also reachable from inside the app (e.g. About). */
export function PublicShell() {
  return <div style={{ maxWidth: 760, margin: "0 auto", padding: "1.5rem" }}><Outlet /></div>;
}

export function ShellRoute() {
  const { isAuthenticated, loading } = useAuth();
  if (loading) return <p className="muted" style={{ padding: "2rem" }}>Loading...</p>;
  return isAuthenticated ? <Layout /> : <PublicShell />;
}
