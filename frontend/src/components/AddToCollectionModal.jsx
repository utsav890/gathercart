import { useEffect, useState } from "react";
import { FolderPlus, Plus, X } from "lucide-react";
import api from "../api/client";
import { useToast } from "../context/ToastContext";

export default function AddToCollectionModal({ product, onClose, onAdded }) {
  const { success: showToast, error: showError } = useToast();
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
      showToast("Added to collection");
      onAdded?.("Added to collection");
      onClose();
    } catch {
      showError("Could not add to collection.");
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
      showToast(`Added to "${col.data.title}"`);
      onAdded?.(`Added to "${col.data.title}"`);
      onClose();
    } catch {
      showError("Could not create collection.");
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-surface-900/50 p-4 backdrop-blur-sm animate-fade-in">
      <div className="w-full max-w-md rounded-3xl border border-surface-200 bg-white p-6 shadow-2xl animate-scale-in">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <FolderPlus className="h-5 w-5 text-brand-700" aria-hidden="true" />
            <h3 className="font-display text-base font-bold text-surface-900">
              Save to Collection
            </h3>
          </div>
          <button onClick={onClose} className="rounded-lg p-1 text-surface-400 transition-colors hover:bg-surface-100">
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <p className="mt-1 text-xs text-surface-500 line-clamp-1">{product.title}</p>

        <div className="mt-4 max-h-52 space-y-2 overflow-y-auto">
          {loading ? (
            <p className="text-sm text-surface-500">Loading your collections...</p>
          ) : collections.length === 0 ? (
            <p className="text-sm text-surface-500">You have no collections yet. Create one below!</p>
          ) : (
            collections.map((col) => (
              <button
                key={col.id}
                disabled={saving}
                onClick={() => addToExisting(col.id)}
                className="flex w-full items-center justify-between rounded-xl border border-surface-200 px-3.5 py-2.5 text-left text-sm transition-colors hover:border-brand-700 hover:bg-brand-50/40"
              >
                <div>
                  <p className="font-semibold text-surface-900">{col.title}</p>
                  <p className="text-xs text-surface-500">
                    {col.items_count} items · {col.is_public ? "Public" : "Private"}
                  </p>
                </div>
                <Plus className="h-4 w-4 text-brand-700" aria-hidden="true" />
              </button>
            ))
          )}
        </div>

        <form onSubmit={createAndAdd} className="mt-4 border-t border-surface-100 pt-4">
          <label className="block text-xs font-medium text-surface-600">
            Or create a new collection
          </label>
          <div className="mt-1.5 flex gap-2">
            <input
              type="text"
              value={newTitle}
              onChange={(e) => setNewTitle(e.target.value)}
              placeholder="e.g. Under ₹500 Finds"
              className="input flex-1"
            />
            <button
              type="submit"
              disabled={saving || !newTitle.trim()}
              className="rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-brand-800 disabled:opacity-50"
            >
              Create
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}