import { useCallback, useEffect, useState } from "react";
import { ShieldAlert } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

const ACTION_OPTIONS = [
  { value: "dismiss_report", label: "Dismiss Report" },
  { value: "remove_product", label: "Remove Product" },
  { value: "remove_link", label: "Remove Malicious Link" },
  { value: "remove_post", label: "Remove Post" },
  { value: "remove_comment", label: "Remove Comment" },
  { value: "flag_price", label: "Flag Price Report" },
  { value: "suspend_user", label: "Suspend User" },
];

export default function ModerationPage() {
  const { user } = useAuth();
  const [reports, setReports] = useState([]);
  const [actions, setActions] = useState([]);
  const [selectedAction, setSelectedAction] = useState({});
  const [reasonInput, setReasonInput] = useState({});
  const [loading, setLoading] = useState(true);

  const isMod = user && ["admin", "moderator"].includes(user.role);

  const loadData = useCallback(async () => {
    if (!isMod) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [repRes, actRes] = await Promise.all([
        api.get("/admin/reports?status_filter=pending"),
        api.get("/admin/actions"),
      ]);
      setReports(repRes.data);
      setActions(actRes.data);
    } finally {
      setLoading(false);
    }
  }, [isMod]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (!isMod) {
    return (
      <div className="rounded-3xl border border-stone-200 bg-white p-8 text-center">
        <ShieldAlert className="mx-auto h-9 w-9 text-amber-600" />
        <h1 className="mt-2 font-display text-xl font-bold text-stone-900">Access Restricted</h1>
        <p className="mt-1 text-sm text-stone-500">
          Moderator or administrator privileges are required to view this area.
        </p>
      </div>
    );
  }

  const handleModerate = async (reportId) => {
    const action = selectedAction[reportId] || "dismiss_report";
    const reason = (reasonInput[reportId] || "Reviewed by moderator").trim();
    await api.post(`/admin/reports/${reportId}/moderate`, { action, reason });
    loadData();
  };

  return (
    <div className="space-y-6">
      <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
        <div className="flex items-center gap-2.5">
          <ShieldAlert className="h-6 w-6 text-amber-700" />
          <div>
            <h1 className="font-display text-2xl font-bold text-stone-900">
              Moderation & Link Safety
            </h1>
            <p className="text-xs text-stone-500">
              Review reported products, malicious links, spam, and suspicious price submissions.
            </p>
          </div>
        </div>
      </section>

      <section className="space-y-3">
        <h2 className="font-display text-lg font-bold text-stone-900">
          Pending Reports ({reports.length})
        </h2>
        {loading ? (
          <div className="h-32 animate-pulse rounded-2xl bg-stone-200/70" />
        ) : reports.length === 0 ? (
          <div className="rounded-2xl border border-dashed border-stone-300 bg-white p-8 text-center text-sm text-stone-500">
            No pending reports in the queue.
          </div>
        ) : (
          reports.map((r) => (
            <div key={r.id} className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-xs font-semibold uppercase text-amber-800">
                  {r.target_type}
                </span>
                <span className="text-xs text-stone-500">
                  Reported by @{r.reporter_username} · {new Date(r.created_at).toLocaleString()}
                </span>
              </div>
              <p className="mt-2 text-sm font-semibold text-stone-900">{r.reason}</p>
              {r.details && <p className="mt-1 text-xs text-stone-600">{r.details}</p>}
              <p className="mt-1 font-mono text-[11px] text-stone-400">Target ID: {r.target_id}</p>

              <div className="mt-3 flex flex-wrap gap-2 border-t border-stone-100 pt-3">
                <select
                  value={selectedAction[r.id] || "dismiss_report"}
                  onChange={(e) =>
                    setSelectedAction((prev) => ({ ...prev, [r.id]: e.target.value }))
                  }
                  className="rounded-xl border border-stone-200 bg-white px-3 py-1.5 text-xs"
                >
                  {ACTION_OPTIONS.map((opt) => (
                    <option key={opt.value} value={opt.value}>
                      {opt.label}
                    </option>
                  ))}
                </select>
                <input
                  type="text"
                  value={reasonInput[r.id] || ""}
                  onChange={(e) =>
                    setReasonInput((prev) => ({ ...prev, [r.id]: e.target.value }))
                  }
                  placeholder="Moderation note..."
                  className="flex-1 min-w-[180px] rounded-xl border border-stone-200 px-3 py-1.5 text-xs"
                />
                <button
                  onClick={() => handleModerate(r.id)}
                  className="rounded-xl bg-emerald-800 px-4 py-1.5 text-xs font-semibold text-white hover:bg-emerald-900"
                >
                  Apply Action
                </button>
              </div>
            </div>
          ))
        )}
      </section>

      <section className="space-y-3">
        <h2 className="font-display text-lg font-bold text-stone-900">Recent Moderation Log</h2>
        <div className="space-y-2">
          {actions.map((a) => (
            <div
              key={a.id}
              className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-stone-200 bg-white px-4 py-2.5 text-xs"
            >
              <div>
                <span className="font-semibold text-stone-900">@{a.moderator_username}</span>{" "}
                performed <span className="font-semibold text-emerald-800">{a.action}</span> on{" "}
                {a.target_type} — {a.reason}
              </div>
              <span className="text-stone-400">{new Date(a.created_at).toLocaleString()}</span>
            </div>
          ))}
        </div>
      </section>
    </div>
  );
}
