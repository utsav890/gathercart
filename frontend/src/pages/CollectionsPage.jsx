import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { Bookmark, FolderHeart, Globe, Lock, Plus } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

export default function CollectionsPage() {
  const { user } = useAuth();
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
    await api.post("/collections", {
      title: form.title.trim(),
      description: form.description.trim() || null,
      is_public: form.is_public,
    });
    setForm({ title: "", description: "", is_public: true });
    setShowCreate(false);
    loadCollections();
  };

  return (
    <div className="space-y-6">
      <section className="flex flex-col justify-between gap-4 rounded-3xl border border-stone-200 bg-white p-6 shadow-sm sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-2xl font-bold text-stone-900">Collections</h1>
          <p className="mt-1 text-sm text-stone-500">
            Curated product boards like Under ₹500 Finds, Hostel Essentials, or Kitchen Upgrades.
          </p>
        </div>
        {user && (
          <button
            onClick={() => setShowCreate((v) => !v)}
            className="inline-flex items-center gap-2 rounded-2xl bg-emerald-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900"
          >
            <Plus className="h-4 w-4" />
            <span>New Collection</span>
          </button>
        )}
      </section>

      {showCreate && (
        <form
          onSubmit={handleCreate}
          className="rounded-3xl border border-emerald-200 bg-white p-5 shadow-sm space-y-3"
        >
          <h2 className="font-display text-base font-bold text-stone-900">Create Collection</h2>
          <input
            type="text"
            required
            value={form.title}
            onChange={(e) => setForm({ ...form, title: e.target.value })}
            placeholder="Collection title (e.g. Best Budget Gadgets)"
            className="w-full rounded-xl border border-stone-200 px-3.5 py-2 text-sm focus:border-emerald-700 focus:outline-none"
          />
          <textarea
            rows={2}
            value={form.description}
            onChange={(e) => setForm({ ...form, description: e.target.value })}
            placeholder="Short description..."
            className="w-full rounded-xl border border-stone-200 px-3.5 py-2 text-sm focus:border-emerald-700 focus:outline-none"
          />
          <div className="flex items-center justify-between">
            <label className="flex items-center gap-2 text-sm text-stone-700">
              <input
                type="checkbox"
                checked={form.is_public}
                onChange={(e) => setForm({ ...form, is_public: e.target.checked })}
                className="h-4 w-4 rounded border-stone-300 text-emerald-800"
              />
              <span>Public collection (discoverable by community)</span>
            </label>
            <button
              type="submit"
              className="rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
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
            className={`rounded-full px-4 py-1.5 text-sm font-medium transition ${
              scope === t.id
                ? "bg-emerald-800 text-white"
                : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {loading ? (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-44 animate-pulse rounded-2xl bg-stone-200/70" />
          ))}
        </div>
      ) : collections.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <FolderHeart className="mx-auto h-8 w-8 text-emerald-800/50" />
          <p className="mt-2 font-display text-lg font-bold text-stone-800">No collections yet</p>
          <p className="mt-1 text-sm text-stone-500">
            Create a collection to organize and share your favorite finds.
          </p>
        </div>
      ) : (
        <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {collections.map((col) => (
            <Link
              key={col.id}
              to={`/collections/${col.id}`}
              className="flex flex-col justify-between rounded-2xl border border-stone-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-emerald-700 hover:shadow-md"
            >
              <div>
                <div className="flex items-center justify-between gap-2">
                  <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-0.5 text-[11px] font-medium text-stone-600">
                    {col.is_public ? (
                      <>
                        <Globe className="h-3 w-3" /> Public
                      </>
                    ) : (
                      <>
                        <Lock className="h-3 w-3" /> Private
                      </>
                    )}
                  </span>
                  <span className="inline-flex items-center gap-1 text-xs text-stone-500">
                    <Bookmark className="h-3.5 w-3.5" /> {col.saves_count}
                  </span>
                </div>
                <h2 className="mt-3 font-display text-lg font-bold text-stone-900">{col.title}</h2>
                {col.description && (
                  <p className="mt-1 text-sm text-stone-500 line-clamp-2">{col.description}</p>
                )}
              </div>
              <div className="mt-4 flex items-center justify-between border-t border-stone-100 pt-3 text-xs text-stone-500">
                <span>by @{col.owner_username}</span>
                <span className="font-semibold text-emerald-800">{col.items_count} products</span>
              </div>
            </Link>
          ))}
        </div>
      )}
    </div>
  );
}
