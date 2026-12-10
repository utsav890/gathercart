import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bell, CheckCheck } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function NotificationsPage() {
  const { user } = useAuth();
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
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadNotifications();
  }, [loadNotifications]);

  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-sm">
        <Bell className="mx-auto h-9 w-9 text-emerald-800/60" />
        <h1 className="mt-3 font-display text-xl font-bold text-stone-900">Notifications</h1>
        <p className="mt-2 text-sm text-stone-500">
          Sign in to see likes, comments, list invites, and new followers.
        </p>
        <Link
          to="/login"
          className="mt-5 inline-block rounded-xl bg-emerald-800 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900"
        >
          Sign in
        </Link>
      </div>
    );
  }

  const markRead = async (id) => {
    await api.post(`/notifications/${id}/read`);
    setNotifications((prev) => prev.map((n) => (n.id === id ? { ...n, is_read: true } : n)));
  };

  const markAllRead = async () => {
    await api.post("/notifications/read-all");
    setNotifications((prev) => prev.map((n) => ({ ...n, is_read: true })));
  };

  return (
    <div className="mx-auto max-w-2xl space-y-5">
      <div className="flex items-center justify-between rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
        <div>
          <h1 className="font-display text-2xl font-bold text-stone-900">Notifications</h1>
          <p className="text-xs text-stone-500">Updates from your community and shared lists</p>
        </div>
        {notifications.some((n) => !n.is_read) && (
          <button
            onClick={markAllRead}
            className="flex items-center gap-1.5 rounded-xl border border-stone-200 px-3 py-1.5 text-xs font-semibold text-stone-700 hover:bg-stone-50"
          >
            <CheckCheck className="h-4 w-4 text-emerald-800" />
            <span>Mark all read</span>
          </button>
        )}
      </div>

      {loading ? (
        <div className="h-40 animate-pulse rounded-3xl bg-stone-200/70" />
      ) : notifications.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <Bell className="mx-auto h-8 w-8 text-stone-400" />
          <p className="mt-2 font-display text-base font-bold text-stone-800">All caught up</p>
          <p className="mt-1 text-sm text-stone-500">
            You will see notifications here when friends interact with your finds or invite you to lists.
          </p>
        </div>
      ) : (
        <div className="space-y-2.5">
          {notifications.map((n) => (
            <div
              key={n.id}
              onClick={() => !n.is_read && markRead(n.id)}
              className={`cursor-pointer rounded-2xl border p-4 transition ${
                n.is_read
                  ? "border-stone-200 bg-white"
                  : "border-emerald-200 bg-emerald-50/50 shadow-sm"
              }`}
            >
              <div className="flex items-start justify-between gap-2">
                <div>
                  <p className="text-sm font-semibold text-stone-900">{n.title}</p>
                  {n.body && <p className="mt-1 text-xs text-stone-600">{n.body}</p>}
                </div>
                {!n.is_read && (
                  <span className="mt-1 h-2.5 w-2.5 shrink-0 rounded-full bg-emerald-700" />
                )}
              </div>
              <p className="mt-2 text-[11px] text-stone-400">
                {new Date(n.created_at).toLocaleString()}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
