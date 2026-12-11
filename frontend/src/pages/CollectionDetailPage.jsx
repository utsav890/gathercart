import { useCallback, useEffect, useState } from "react";
import { useParams } from "react-router-dom";
import { Bookmark, Globe, Lock, Share2, Trash2 } from "lucide-react";
import api from "../api/client";
import ProductCard from "../components/ProductCard";
import SafeLinkModal from "../components/SafeLinkModal";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";
import { useToast } from "../context/ToastContext";

export default function CollectionDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const { success: showToast, error: showError, warning: showWarning } = useToast();
  const [collection, setCollection] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const loadCollection = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const res = await api.get(`/collections/${id}`);
      setCollection(res.data);
    } catch (err) {
      setError(err.response?.data?.detail || "Collection unavailable.");
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadCollection();
  }, [loadCollection]);

  const toggleSaveCollection = async () => {
    if (!user) return showWarning("Sign in to save collections.");
    try {
      const res = await api.post(`/collections/${collection.id}/save`);
      setCollection((prev) => ({
        ...prev,
        is_saved: res.data.saved,
        saves_count: res.data.saves_count,
      }));
    } catch {
      showError("Could not save collection.");
    }
  };

  const toggleVisibility = async () => {
    try {
      const res = await api.patch(`/collections/${collection.id}`, {
        is_public: !collection.is_public,
      });
      setCollection((prev) => ({ ...prev, is_public: res.data.is_public }));
      showToast(`Collection is now ${res.data.is_public ? "Public" : "Private"}.`);
    } catch {
      showError("Could not update visibility.");
    }
  };

  const removeItem = async (productId) => {
    try {
      await api.delete(`/collections/${collection.id}/items/${productId}`);
      loadCollection();
    } catch {
      showError("Could not remove item.");
    }
  };

  const handleShare = () => {
    navigator.clipboard?.writeText(window.location.href);
    showToast("Collection link copied!");
  };

  if (loading) return <div className="h-64 animate-pulse rounded-3xl bg-surface-200/70" />;
  if (error || !collection) {
    return (
      <div className="rounded-3xl border border-surface-200 bg-white p-8 text-center">
        <p className="font-display text-lg font-bold text-surface-800">{error || "Not found"}</p>
      </div>
    );
  }

  const isOwner = user?.id === collection.owner_id;

  return (
    <div className="space-y-6">
      <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1 rounded-full bg-surface-100 px-3 py-1 text-xs font-medium text-surface-600">
              {collection.is_public ? (
                <>
                  <Globe className="h-3.5 w-3.5" aria-hidden="true" /> Public Collection
                </>
              ) : (
                <>
                  <Lock className="h-3.5 w-3.5" aria-hidden="true" /> Private Collection
                </>
              )}
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold text-surface-900">
              {collection.title}
            </h1>
            {collection.description && (
              <p className="mt-1 text-sm text-surface-500">{collection.description}</p>
            )}
            <p className="mt-2 text-xs text-surface-500">
              Curated by @{collection.owner_username} · {collection.items.length} products
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            {isOwner && (
              <button
                onClick={toggleVisibility}
                className="rounded-xl border border-surface-200 px-3.5 py-2 text-xs font-semibold text-surface-700 transition-colors hover:bg-surface-50"
              >
                Make {collection.is_public ? "Private" : "Public"}
              </button>
            )}
            <button
              onClick={toggleSaveCollection}
              className={`flex items-center gap-1.5 rounded-xl px-3.5 py-2 text-xs font-semibold transition-all ${
                collection.is_saved
                  ? "bg-success-50 text-success-800"
                  : "border border-surface-200 text-surface-700 hover:bg-surface-50"
              }`}
            >
              <Bookmark className={`h-4 w-4 ${collection.is_saved ? "fill-success-800" : ""}`} aria-hidden="true" />
              <span>Save ({collection.saves_count})</span>
            </button>
            <button
              onClick={handleShare}
              className="flex items-center gap-1.5 rounded-xl bg-brand-700 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-brand-800"
            >
              <Share2 className="h-4 w-4" aria-hidden="true" />
              <span>Share</span>
            </button>
          </div>
        </div>
      </section>

      {collection.items.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center">
          <p className="font-display text-base font-bold text-surface-800">
            This collection has no products yet
          </p>
          <p className="mt-1 text-sm text-surface-500">
            Browse Discover and tap the folder icon on any product to add it here.
          </p>
        </div>
      ) : (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {collection.items.map((item) => (
            <div key={item.id} className="relative">
              <ProductCard
                product={item.product}
                onOpenSafeLink={openSafeLink}
                onAddToCart={async (pid) => {
                  if (!user) return showWarning("Sign in first.");
                  try {
                    await api.post("/cart/items", { product_id: pid, quantity: 1 });
                    showToast("Added to Organizer Cart!");
                  } catch {
                    showError("Could not add to cart.");
                  }
                }}
              />
              {isOwner && (
                <button
                  onClick={() => removeItem(item.product.id)}
                  className="absolute right-3 top-3 rounded-full bg-white/95 p-1.5 text-danger-600 shadow-sm hover:bg-danger-50"
                  title="Remove from collection"
                  aria-label="Remove from collection"
                >
                  <Trash2 className="h-4 w-4" aria-hidden="true" />
                </button>
              )}
            </div>
          ))}
        </div>
      )}

      <SafeLinkModal linkInfo={safeLinkInfo} onClose={closeSafeLink} />
    </div>
  );
}