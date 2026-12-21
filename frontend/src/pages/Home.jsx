import { useAuth } from "../auth/AuthContext";

// Placeholder until the dashboard is built in the next commit.
export default function Home() {
  const { user, logout } = useAuth();
  return (
    <div style={{ padding: "2rem" }}>
      <h1>Welcome, {user.first_name}</h1>
      <p className="muted">Role: {user.role}</p>
      <button onClick={logout}>Sign out</button>
    </div>
  );
}
