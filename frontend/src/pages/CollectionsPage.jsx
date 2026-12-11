import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bookmark, FolderHeart, Globe, Lock, Plus } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

export default function CollectionsPage() {
  const { user } = useAuth();
  const { success: showToast, error: showError } = useToast();
  const [scope, setScope] = useState("all");
  const [collections, setCollections] = useState([]);
  const [loading, setLoading] = useState(true);
  const [showCreate, setShowCreate] = useState(false);
  const [form, setForm] = useState({ title: "", description: "", is_public: true });

  const loadCollections = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get("/collections", { params: { scope } });
      setCollections(res.data);
    } catch {
      setCollections([]);
    } finally {
      setLoading(false);
    }
  }, [scope]);

  useEffect(() => {
    loadCollections();
  }, [loadCollections]);

  const handleCreate = async (e) => {
    e.preventDefault();
    if (!form.title.trim()) return;
    try {
      await api.post("/collections", {
        title: form.title.trim(),
        description: form.description.trim() || null,
        is_public: form.is_public,
      });
      setForm({ title: "", description: "", is_public: true });
      setShowCreate(false);
      loadCollections();
      showToast("Collection created!");
    } catch {
      showError("Could not create collection.");
    }
  };

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 rounded-3xl border border-surface-200 bg-white p-6 shadow-sm sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-2xl font-bold text-surface-900">Collections</h1>
          <p className="mt-1 text-sm text-surface-500">
            Curated product boards like Under ₹500 Finds, Hostel Essentials, or Kitchen Upgrades.
          </p>
        </div>
        {user && (
          <button
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-2 rounded-2xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-800"
          >
            <Plus className="h-4 w-4" aria-hidden="true" />
            <span>New Collection</span>
          </button>
        )}
      </section>

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="rounded-3xl border border-brand-200 bg-white p-5 shadow-sm space-y-3"
        >
          <h2 className="font-display text-base font-bold text-surface-900">Create Collection</h2>
          <input
            type="text"
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="Collection title (e.g. Best Budget Gadgets)"
            className="input"
          />
          <textarea
            rows={2}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            placeholder="Short description..."
            className="input resize-y"
          />
          <div className="flex items-center justify-between">
            <label className="flex items-center gap-2 text-sm text-surface-700 cursor-pointer">
              <input
                type="checkbox"
                checked={form.is_public}
                onChange={(e) => setForm({ ...form, is_public: e.target.checked })}
                className="h-4 w-4 rounded border-surface-300 text-brand-700 focus:ring-brand-500/20"
              />
              <span>Public collection (discoverable by community)</span>
            </label>
            <button
              type="submit"
              className="rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800 transition-colors"
            >
              Create
            </button>
          </div>
        </form>
      )}

      <div className="flex gap-2">
        {[
          { id: "all", label: "Explore" },
          ...(user
            ? [
                { id: "mine", label: "My Collections" },
                { id: "saved", label: "Saved" },
              ]
            : []),
        ].map((t) => (
          <button
            key={t.id}
            onClick={() => setScope(t.id)}
            className={`rounded-full px-4 py-1.5 text-sm font-medium transition-all ${
              scope === t.id
                ? "bg-brand-700 text-white shadow-sm"
                : "border border-surface-200 bg-white text-surface-700 hover:bg-surface-50"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="animate-pulse rounded-2xl bg-surface-200/70 aspect-[3/4]" />
          ))}
        </div>
      ) : collections.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center">
          <FolderHeart className="mx-auto h-8 w-8 text-brand-700/50" aria-hidden="true" />
          <p className="mt-2 font-display text-lg font-bold text-surface-800">No collections yet</p>
          <p className="mt-1 text-sm text-surface-500">
            Create a collection to organize and share your favorite finds.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {collections.map((col) => (
            <Link
              key={col.id}
              to={`/collections/${col.id}`}
              className="flex flex-col justify-between rounded-2xl border border-surface-200 bg-white p-5 shadow-sm transition-all hover:-translate-y-0.5 hover:border-brand-700 hover:shadow-md"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1 rounded-full bg-surface-100 px-2.5 py-0.5 text-[11px] font-medium text-surface-600">
                    {col.is_public ? (
                      <>
                        <Globe className="h-3 w-3" aria-hidden="true" /> Public
                      </>
                    ) : (
                      <>
                        <Lock className="h-3 w-3" aria-hidden="true" /> Private
                      </>
                    )}
                  </span>
                  <span className="inline-flex items-center gap-1 text-xs text-surface-500">
                    <Bookmark className="h-3.5 w-3.5" aria-hidden="true" /> {col.saves_count}
                  </span>
                </div>
                <h2 className="mt-3 font-display text-lg font-bold text-surface-900">{col.title}</h2>
                {col.description && (
                  <p className="mt-1 text-sm text-surface-500 line-clamp-2">{col.description}</p>
                )}
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-surface-100 pt-3 text-xs text-surface-500">
                <span>by @{col.owner_username}</span>
                <span className="font-semibold text-brand-700">{col.items_count} products</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}