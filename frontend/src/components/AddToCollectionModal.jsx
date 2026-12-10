import { useEffect, useState } from "react";
import { FolderPlus, Plus, X } from "lucide-react";
import api from "../api/client";

export default function AddToCollectionModal({ product, onClose, onAdded }) {
  const [collections, setCollections] = useState([]);
  const [newTitle, setNewTitle] = useState("");
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!product) return;
    setLoading(true);
    api
      .get("/collections?scope=mine")
      .then((res) => setCollections(res.data))
      .catch(() => setCollections([]))
      .finally(() => setLoading(false));
  }, [product]);

  if (!product) return null;

  const addToExisting = async (collectionId) => {
    setSaving(true);
    try {
      await api.post(`/collections/${collectionId}/items`, { product_id: product.id });
      onAdded?.("Added to collection");
      onClose();
    } finally {
      setSaving(false);
    }
  };

  const createAndAdd = async (e) => {
    e.preventDefault();
    if (!newTitle.trim()) return;
    setSaving(true);
    try {
      const col = await api.post("/collections", { title: newTitle.trim(), is_public: true });
      await api.post(`/collections/${col.data.id}/items`, { product_id: product.id });
      onAdded?.(`Added to "${col.data.title}"`);
      onClose();
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-stone-200 bg-white p-6 shadow-xl">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FolderPlus className="h-5 w-5 text-emerald-800" />
            <h3 className="font-display text-base font-bold text-stone-900">
              Save to Collection
            </h3>
          </div>
          <button onClick={onClose} className="rounded-lg p-1 text-stone-400 hover:bg-stone-100">
            <X className="h-5 w-5" />
          </button>
        </div>

        <p className="mt-1 text-xs text-stone-500 line-clamp-1">{product.title}</p>

        <div className="mt-4 max-h-52 space-y-2 overflow-y-auto">
          {loading ? (
            <p className="text-sm text-stone-500">Loading your collections...</p>
          ) : collections.length === 0 ? (
            <p className="text-sm text-stone-500">You have no collections yet. Create one below!</p>
          ) : (
            collections.map((col) => (
              <button
                key={col.id}
                disabled={saving}
                onClick={() => addToExisting(col.id)}
                className="flex w-full items-center justify-between rounded-xl border border-stone-200 px-3.5 py-2.5 text-left text-sm transition hover:border-emerald-700 hover:bg-emerald-50/40"
              >
                <div>
                  <p className="font-semibold text-stone-900">{col.title}</p>
                  <p className="text-xs text-stone-500">
                    {col.items_count} items · {col.is_public ? "Public" : "Private"}
                  </p>
                </div>
                <Plus className="h-4 w-4 text-emerald-800" />
              </button>
            ))
          )}
        </div>

        <form onSubmit={createAndAdd} className="mt-4 border-t border-stone-100 pt-4">
          <label className="block text-xs font-medium text-stone-600">
            Or create a new collection
          </label>
          <div className="mt-1.5 flex gap-2">
            <input
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="e.g. Under ₹500 Finds"
              className="flex-1 rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
            />
            <button
              type="submit"
              disabled={saving || !newTitle.trim()}
              className="rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900 disabled:opacity-50"
            >
              Create
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}
