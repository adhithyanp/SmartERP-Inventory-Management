import { useEffect, useState } from "react";
import { Link, NavLink, Outlet } from "react-router-dom";
import { api } from "../api/client.js";
import { useAuth } from "../context/AuthContext.jsx";

const links = [
  { to: "/", label: "Dashboard", end: true },
  { to: "/customers", label: "Customers & Store" },
  { to: "/suppliers", label: "Suppliers & B2B Orders" },
  { to: "/products", label: "Products" },
  { to: "/inventory", label: "Inventory Ledger" },
  // Forecast and assistant are limited to these roles (also enforced by the backend).
  { to: "/forecast", label: "Forecast & Risk", roles: ["admin", "manager", "purchase", "warehouse"] },
  { to: "/assistant", label: "AI Assistant", roles: ["admin", "manager", "purchase", "warehouse"] },
];

export default function Layout() {
  const { user, logout } = useAuth();
  const [notifications, setNotifications] = useState([]);
  const [showNotifDropdown, setShowNotifDropdown] = useState(false);

  const loadNotifications = () => {
    api("/notifications")
      .then(setNotifications)
      .catch(() => {});
  };

  useEffect(() => {
    loadNotifications();
    const interval = setInterval(loadNotifications, 15000); // Poll every 15s for new notifications
    return () => clearInterval(interval);
  }, []);

  const unreadCount = notifications.filter((n) => !n.is_read).length;

  async function markAllRead() {
    try {
      await api("/notifications/read-all", { method: "POST" });
      loadNotifications();
    } catch (_) {}
  }

  async function handleNotificationClick(notif) {
    if (!notif.is_read) {
      await api(`/notifications/${notif.id}/read`, { method: "POST" }).catch(() => {});
      loadNotifications();
    }
    setShowNotifDropdown(false);
  }

  return (
    <div className="flex min-h-screen">
      <aside className="w-60 shrink-0 bg-slate-900 p-4 text-slate-200">
        <div className="mb-6 flex items-center gap-2 px-2 text-xl font-bold text-white">
          <span className="text-2xl text-indigo-400">⚡</span>
          <span>SmartERP</span>
        </div>
        <nav className="space-y-1">
          {links
            .filter((l) => !l.roles || l.roles.includes(user?.role))
            .map((l) => (
              <NavLink
                key={l.to}
                to={l.to}
                end={l.end}
                className={({ isActive }) =>
                  `block rounded-md px-3 py-2 text-sm font-medium transition ${
                    isActive ? "bg-indigo-600 text-white shadow-sm" : "text-slate-300 hover:bg-slate-800 hover:text-white"
                  }`
                }
              >
                {l.label}
              </NavLink>
            ))}
        </nav>

        {/* Role badge in sidebar footer */}
        <div className="mt-8 rounded-lg bg-slate-800/60 p-3 text-xs text-slate-400">
          <p className="font-semibold text-slate-200">Active Role:</p>
          <p className="capitalize text-indigo-400">{user?.role || "Staff"}</p>
          <p className="mt-1 text-[11px] text-slate-500">Inventory &amp; Forecasting System</p>
        </div>
      </aside>

      <div className="flex-1">
        <header className="flex items-center justify-between border-b border-slate-200 bg-white px-6 py-3 text-sm">
          <div className="text-xs text-slate-400">
            SmartERP &bull; Small Business Inventory &amp; Procurement
          </div>

          <div className="flex items-center gap-5">
            {/* Notification Bell Dropdown */}
            <div className="relative">
              <button
                onClick={() => setShowNotifDropdown(!showNotifDropdown)}
                className="relative rounded-full p-1.5 text-slate-600 hover:bg-slate-100 transition"
                title="Notifications"
              >
                <span className="text-lg">🔔</span>
                {unreadCount > 0 && (
                  <span className="absolute -top-1 -right-1 flex h-5 w-5 items-center justify-center rounded-full bg-red-600 text-[11px] font-bold text-white">
                    {unreadCount}
                  </span>
                )}
              </button>

              {showNotifDropdown && (
                <div className="absolute right-0 z-50 mt-2 w-80 rounded-lg border border-slate-200 bg-white shadow-xl">
                  <div className="flex items-center justify-between border-b border-slate-100 p-3">
                    <span className="text-xs font-bold uppercase tracking-wider text-slate-700">
                      Notifications ({unreadCount} unread)
                    </span>
                    {unreadCount > 0 && (
                      <button
                        onClick={markAllRead}
                        className="text-xs text-indigo-600 hover:underline"
                      >
                        Mark all as read
                      </button>
                    )}
                  </div>
                  <div className="max-h-80 overflow-y-auto divide-y divide-slate-100 text-xs">
                    {notifications.length === 0 ? (
                      <p className="p-4 text-center text-slate-400">No notifications yet.</p>
                    ) : (
                      notifications.slice(0, 10).map((n) => (
                        <div
                          key={n.id}
                          onClick={() => handleNotificationClick(n)}
                          className={`cursor-pointer p-3 transition hover:bg-slate-50 ${
                            !n.is_read ? "bg-indigo-50/50 font-medium" : "text-slate-600"
                          }`}
                        >
                          <div className="flex items-center justify-between">
                            <strong className="text-slate-800">{n.title}</strong>
                            <span className="text-[10px] text-slate-400">
                              {new Date(n.created_at).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}
                            </span>
                          </div>
                          <p className="mt-1 text-[11px] text-slate-600">{n.message}</p>
                          {n.link && (
                            <Link to={n.link} className="mt-1.5 inline-block text-[11px] font-semibold text-indigo-600 hover:underline">
                              View details &rarr;
                            </Link>
                          )}
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            <span>
              {user?.full_name}{" "}
              <span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-bold uppercase text-slate-700">
                {user?.role}
              </span>
            </span>
            <button onClick={logout} className="font-medium text-indigo-600 hover:underline">
              Log out
            </button>
          </div>
        </header>

        <main className="mx-auto max-w-6xl space-y-6 p-6">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
