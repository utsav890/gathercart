import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function NotificationsPage() {
  const { user } = useAuth();
  const { success: showToast, error: showError } = useToast();
  const [notifications, setNotifications] = useState([]);
  const [loading, setLoading] = useState(true);

  const loadNotifications = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const res = await api.get("/notifications");
      setNotifications(res.data);
    } catch {
      showError("Could not load notifications.");
    } finally {
      setLoading(false);
    }
  }, [user, showError]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-surface-200 bg-white p-8 text-center shadow-sm">
        <div className="mx-auto flex h-12 w-12 items-center justify-center rounded-2xl bg-brand-50">
          <Bell className="h-6 w-6 text-brand-700" aria-hidden="true" />
        </div>
        <h1 className="mt-3 font-display text-xl font-bold text-surface-900">Notifications</h1>
        <p className="mt-2 text-sm text-surface-500">
          Sign in to see likes, comments, list invites, and new followers.
        </p>
        <Link
          to="/login"
          className="mt-5 inline-block rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white hover:bg-brand-800"
        >
          Sign in
        </Link>
      </div>
    );
  }

  const markRead = async (id) => {
    try {
      await api.post(`/notifications/${id}/read`);
      setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
    } catch {
      showError("Could not mark as read.");
    }
  };

  const markAllRead = async () => {
    try {
      await api.post("/notifications/read-all");
      setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
    } catch {
      showError("Could not mark all as read.");
    }
  };

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="flex items-center justify-between rounded-3xl border border-surface-200 bg-white p-5 shadow-sm">
        <div>
          <h1 className="font-display text-2xl font-bold text-surface-900">Notifications</h1>
          <p className="text-xs text-surface-500">Updates from your community and shared lists</p>
        </div>
        {notifications.some((n) => !n.is_read) && (
          <button
            onClick={markAllRead}
            className="flex items-center gap-1.5 rounded-xl border border-surface-200 px-3 py-1.5 text-xs font-semibold text-surface-700 transition-colors hover:bg-surface-50"
          >
            <CheckCheck className="h-4 w-4 text-success-700" aria-hidden="true" />
            <span>Mark all read</span>
          </button>
        )}
      </div>

      {loading ? (
        <div className="h-40 animate-pulse rounded-3xl bg-surface-200/70" />
      ) : notifications.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center">
          <Bell className="mx-auto h-8 w-8 text-surface-400" aria-hidden="true" />
          <p className="mt-2 font-display text-base font-bold text-surface-800">All caught up</p>
          <p className="mt-1 text-sm text-surface-500">
            You will see notifications here when friends interact with your finds or invite you to lists.
          </p>
        </div>
      ) : (
        <div className="space-y-2.5">
          {notifications.map((n) => (
            <div
              key={n.id}
              onClick={() => !n.is_read && markRead(n.id)}
              className={`cursor-pointer rounded-2xl border p-4 transition-all ${
                n.is_read
                  ? "border-surface-200 bg-white"
                  : "border-brand-200 bg-brand-50/50 shadow-sm"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-semibold text-surface-900">{n.title}</p>
                  {n.body && <p className="mt-1 text-xs text-surface-600">{n.body}</p>}
                </div>
                {!n.is_read && (
                  <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-brand-700" aria-hidden="true" />
                )}
              </div>
              <p className="mt-2 text-[11px] text-surface-400">
                {new Date(n.created_at).toLocaleString()}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}