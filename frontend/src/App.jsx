import { Navigate, Route, Routes } from "react-router-dom";
import { useAuth } from "./context/AuthContext.jsx";
import Layout from "./layouts/Layout.jsx";
import Login from "./pages/Login.jsx";
import Dashboard from "./pages/Dashboard.jsx";
import Customers from "./pages/Customers.jsx";
import Suppliers from "./pages/Suppliers.jsx";
import Products from "./pages/Products.jsx";
import Inventory from "./pages/Inventory.jsx";
import Forecast from "./pages/Forecast.jsx";
import Assistant from "./pages/Assistant.jsx";

// Must match FORECAST_READ / AI_ASK in backend/app/core/permissions.py (the backend enforces it too).
export const INSIGHT_ROLES = ["admin", "manager", "purchase", "warehouse"];

function Protected({ children }) {
  const { user, loading } = useAuth();
  if (loading) return <p className="p-8 text-slate-500">Loading…</p>;
  return user ? children : <Navigate to="/login" replace />;
}

function RoleOnly({ roles, children }) {
  const { user } = useAuth();
  if (!roles.includes(user?.role)) {
    return <p className="rounded-md bg-red-50 px-4 py-3 text-sm text-red-700">Your role does not have access to this page.</p>;
  }
  return children;
}

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<Login />} />
      <Route
        element={
          <Protected>
            <Layout />
          </Protected>
        }
      >
        <Route path="/" element={<Dashboard />} />
        <Route path="/customers" element={<Customers />} />
        <Route path="/suppliers" element={<Suppliers />} />
        <Route path="/products" element={<Products />} />
        <Route path="/inventory" element={<Inventory />} />
        <Route
          path="/forecast"
          element={
            <RoleOnly roles={INSIGHT_ROLES}>
              <Forecast />
            </RoleOnly>
          }
        />
        <Route
          path="/assistant"
          element={
            <RoleOnly roles={INSIGHT_ROLES}>
              <Assistant />
            </RoleOnly>
          }
        />
      </Route>
      <Route path="*" element={<Navigate to="/" replace />} />
    </Routes>
  );
}
