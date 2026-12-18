import { Bell, LogOut, UtensilsCrossed } from "lucide-react";
import { useState } from "react";
import { useAuth } from "../context/AuthContext";

const ROLE_LABELS = {
  customer: "Customer",
  restaurant: "Restaurant Partner",
  delivery: "Delivery Partner",
};

export default function Navbar({ notifications = [], onRefresh }) {
  const { user, backendMeta, logout } = useAuth();
  const [showAlerts, setShowAlerts] = useState(false);

  return (
    <header className="sticky top-0 z-30 border-b border-slate-200 bg-white/95 backdrop-blur">
      <div className="mx-auto flex max-w-7xl items-center justify-between px-4 py-3 sm:px-6">
        <div className="flex items-center gap-3">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-500 text-white shadow-sm">
            <UtensilsCrossed className="h-5 w-5" />
          </div>
          <div>
            <div className="flex items-center gap-2">
              <span className="text-lg font-bold tracking-tight text-slate-900">
                CloudBite
              </span>
              <span className="hidden rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-600 sm:inline-block">
                Store: {backendMeta.storage_backend} · Alerts:{" "}
                {backendMeta.notifier_backend} · Sync: {backendMeta.realtime_sync || "sse"}
              </span>
            </div>
            <p className="text-xs text-slate-500">
              AWS-Powered Food Delivery Platform
            </p>
          </div>
        </div>

        <div className="flex items-center gap-3">
          <div className="relative">
            <button
              type="button"
              onClick={() => {
                setShowAlerts((prev) => !prev);
                if (onRefresh) onRefresh();
              }}
              className="relative flex h-9 w-9 items-center justify-center rounded-lg border border-slate-200 text-slate-600 transition hover:bg-slate-100"
              title="Order Event Notifications"
            >
              <Bell className="h-4 w-4" />
              {notifications.length > 0 && (
                <span className="absolute -right-1 -top-1 flex h-4 min-w-[16px] items-center justify-center rounded-full bg-brand-500 px-1 text-[10px] font-bold text-white">
                  {Math.min(notifications.length, 9)}
                </span>
              )}
            </button>

            {showAlerts && (
              <div className="absolute right-0 mt-2 w-80 rounded-xl border border-slate-200 bg-white p-3 shadow-xl">
                <div className="mb-2 flex items-center justify-between">
                  <span className="text-xs font-semibold uppercase tracking-wider text-slate-500">
                    Notification Feed
                  </span>
                  <button
                    type="button"
                    onClick={() => setShowAlerts(false)}
                    className="text-xs text-slate-400 hover:text-slate-600"
                  >
                    Close
                  </button>
                </div>
                {notifications.length === 0 ? (
                  <p className="py-4 text-center text-xs text-slate-400">
                    No recent notifications yet.
                  </p>
                ) : (
                  <div className="max-h-64 space-y-2 overflow-y-auto">
                    {notifications.slice(0, 8).map((n) => (
                      <div
                        key={n.notification_id}
                        className="rounded-lg border border-slate-100 bg-slate-50 p-2 text-xs"
                      >
                        <div className="flex items-center justify-between font-semibold text-slate-700">
                          <span>{n.event_type}</span>
                          <span className="text-[10px] font-normal text-slate-400">
                            {n.channel}
                          </span>
                        </div>
                        <p className="mt-0.5 text-slate-600">{n.message}</p>
                      </div>
                    ))}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="hidden text-right sm:block">
            <p className="text-sm font-semibold text-slate-800">{user.name}</p>
            <p className="text-xs font-medium text-brand-600">
              {ROLE_LABELS[user.role] || user.role}
            </p>
          </div>

          <button
            type="button"
            onClick={logout}
            className="inline-flex items-center gap-1.5 rounded-lg border border-slate-200 bg-white px-3 py-1.5 text-xs font-semibold text-slate-700 transition hover:bg-slate-100"
          >
            <LogOut className="h-3.5 w-3.5" />
            Sign out
          </button>
        </div>
      </div>
    </header>
  );
}
