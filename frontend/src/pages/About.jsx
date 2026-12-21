import { Link } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";

export default function About() {
  const { isAuthenticated } = useAuth();
  return (
    <div>
      <h1>About InvoiceMatch</h1>
      <div className="card">
        <p>
          InvoiceMatch is an accounts-payable application that performs <strong>three-way matching</strong>. Before a vendor
          invoice is paid, it is compared with the <strong>purchase order</strong> (what was ordered and at what price) and the{" "}
          <strong>goods receipt</strong> (what actually arrived). Clean invoices move on automatically; discrepancies go to an
          exception queue for a person to review.
        </p>
      </div>

      <h2>How an invoice moves through the system</h2>
      <div className="card">
        <ol>
          <li>A clerk raises a purchase order and records goods receipts as deliveries arrive.</li>
          <li>The vendor's invoice is submitted against the purchase order. Duplicate invoice numbers are refused.</li>
          <li>Matching checks the unit price and the billed quantity against the order and the receipts, within configurable tolerances.</li>
          <li>A matching invoice is sent for approval. Larger amounts need a second, different approver. Nobody approves their own submission.</li>
          <li>Every important action is written to an audit log.</li>
        </ol>
      </div>

      <h2>Roles</h2>
      <div className="card">
        <ul>
          <li><strong>Admin</strong>: everything, including user roles, tolerances and the audit log.</li>
          <li><strong>AP Clerk</strong>: vendors, purchase orders, receipts, invoices, matching and the exception queue.</li>
          <li><strong>Approver</strong>: approves or declines matched invoices.</li>
          <li><strong>Viewer</strong>: read-only access. New accounts start here.</li>
        </ul>
      </div>

      <h2>Built with</h2>
      <div className="card">
        <p className="muted" style={{ margin: 0 }}>
          Python, Django REST Framework and MySQL for the core API; a FastAPI service for bulk CSV import; React with Vite for this
          interface; JWT authentication with role-based access control.
        </p>
      </div>
      <p>{isAuthenticated ? <Link to="/">Back to dashboard</Link> : <Link to="/login">Back to sign in</Link>}</p>
    </div>
  );
}
