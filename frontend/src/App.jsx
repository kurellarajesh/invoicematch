import { BrowserRouter, Navigate, Route, Routes } from "react-router-dom";
import { AuthProvider } from "./auth/AuthContext";
import { ProtectedRoute, RoleRoute } from "./auth/ProtectedRoute";
import Layout, { ShellRoute } from "./components/Layout";
import About from "./pages/About";
import Dashboard from "./pages/Dashboard";
import AdminAudit from "./pages/AdminAudit";
import AdminRules from "./pages/AdminRules";
import AdminUsers from "./pages/AdminUsers";
import Approvals from "./pages/Approvals";
import Exceptions from "./pages/Exceptions";
import ForgotPassword from "./pages/ForgotPassword";
import ImportInvoices from "./pages/ImportInvoices";
import InvoiceDetail from "./pages/InvoiceDetail";
import InvoiceNew from "./pages/InvoiceNew";
import Invoices from "./pages/Invoices";
import Login from "./pages/Login";
import Profile from "./pages/Profile";
import PurchaseOrderDetail from "./pages/PurchaseOrderDetail";
import PurchaseOrderNew from "./pages/PurchaseOrderNew";
import PurchaseOrders from "./pages/PurchaseOrders";
import Vendors from "./pages/Vendors";
import Register from "./pages/Register";
import ResetPassword from "./pages/ResetPassword";

export default function App() {
  return (
    <BrowserRouter>
      <AuthProvider>
        <Routes>
          <Route path="/login" element={<Login />} />
          <Route path="/register" element={<Register />} />
          <Route path="/forgot-password" element={<ForgotPassword />} />
          <Route path="/reset-password" element={<ResetPassword />} />
          {/* Public page that is also shown inside the app shell for signed-in users */}
          <Route element={<ShellRoute />}>
            <Route path="/about" element={<About />} />
          </Route>
          <Route element={<ProtectedRoute />}>
            <Route element={<Layout />}>
              <Route path="/" element={<Dashboard />} />
              <Route path="/profile" element={<Profile />} />
              <Route path="/vendors" element={<Vendors />} />
              <Route path="/purchase-orders" element={<PurchaseOrders />} />
              <Route element={<RoleRoute roles={["ADMIN", "AP_CLERK"]} />}>
                <Route path="/purchase-orders/new" element={<PurchaseOrderNew />} />
              </Route>
              <Route path="/purchase-orders/:id" element={<PurchaseOrderDetail />} />
              <Route path="/invoices" element={<Invoices />} />
              <Route element={<RoleRoute roles={["ADMIN", "AP_CLERK"]} />}>
                <Route path="/invoices/new" element={<InvoiceNew />} />
              </Route>
              <Route path="/invoices/:id" element={<InvoiceDetail />} />
              <Route path="/exceptions" element={<Exceptions />} />
              <Route element={<RoleRoute roles={["ADMIN", "AP_CLERK"]} />}>
                <Route path="/import" element={<ImportInvoices />} />
              </Route>
              <Route element={<RoleRoute roles={["ADMIN"]} />}>
                <Route path="/admin/users" element={<AdminUsers />} />
                <Route path="/admin/rules" element={<AdminRules />} />
                <Route path="/admin/audit" element={<AdminAudit />} />
              </Route>
              <Route element={<RoleRoute roles={["APPROVER", "ADMIN"]} />}>
                <Route path="/approvals" element={<Approvals />} />
              </Route>
            </Route>
          </Route>
          <Route path="*" element={<Navigate to="/" replace />} />
        </Routes>
      </AuthProvider>
    </BrowserRouter>
  );
}
