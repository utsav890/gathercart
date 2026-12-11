import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  AlertTriangle,
  Bookmark,
  ExternalLink,
  Flag,
  FolderPlus,
  ShoppingBag,
  Tag,
  Share2,
} from "lucide-react";
import api from "../api/client";
import AddToCollectionModal from "../components/AddToCollectionModal";
import { formatPrice } from "../components/ProductCard";
import ReportModal from "../components/ReportModal";
import SafeLinkModal from "../components/SafeLinkModal";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";
import { useToast } from "../context/ToastContext";

function ProductDetailSkeleton() {
  return (
    <div className="space-y-6 animate-pulse">
      <div className="grid gap-6 rounded-3xl border border-surface-200 bg-white p-5 shadow-sm md:grid-cols-2 md:p-7">
        <div className="skeleton aspect-[4/3] rounded-2xl" />
        <div className="flex flex-col space-y-4">
          <div className="skeleton h-5 w-48 rounded-full" />
          <div className="skeleton-title w-3/4" />
          <div className="skeleton h-10 w-32 rounded-xl" />
          <div className="skeleton h-4 w-48 rounded-lg" />
          <div className="skeleton-text w-full" />
          <div className="skeleton-text w-2/3" />
          <div className="mt-auto flex flex-wrap gap-2">
            <div className="skeleton flex-1 h-11 rounded-xl" />
            <div className="skeleton h-11 w-11 rounded-xl" />
            <div className="skeleton h-11 w-11 rounded-xl" />
            <div className="skeleton h-11 w-11 rounded-xl" />
          </div>
        </div>
      </div>
      <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
        <div className="skeleton-title w-48 mb-4" />
        <div className="space-y-2">
          {[1, 2, 3].map((n) => (
            <div key={n} className="skeleton h-10 w-full rounded-xl" />
          ))}
        </div>
      </section>
    </div>
  );
}

export default function ProductDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const { success: showToast, error: showError, warning: showWarning } = useToast();
  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [priceForm, setPriceForm] = useState({ observed_price: "", currency: "INR", location_pin: "" });
  const [showCollectionModal, setShowCollectionModal] = useState(false);
  const [reportTarget, setReportTarget] = useState(null);

  const loadProduct = useCallback(async () => {
    setLoading(true);
    try {
      const res = await api.get(`/products/${id}`);
      setProduct(res.data);
    } catch {
      setProduct(null);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadProduct();
  }, [loadProduct]);

  const handleSave = async () => {
    if (!user) return showWarning("Sign in to save products.");
    try {
      const res = await api.post(`/products/${id}/save`);
      setProduct((prev) => ({ ...prev, is_saved: res.data.saved, saves_count: res.data.saves_count }));
      showToast(res.data.saved ? "Saved to your collection!" : "Removed from saved.");
    } catch {
      showError("Could not save product.");
    }
  };

  const handleAddToCart = async () => {
    if (!user) return showWarning("Sign in to add to Organizer Cart.");
    try {
      await api.post("/cart/items", { product_id: id, quantity: 1 });
      showToast("Added to your Organizer Cart!");
    } catch {
      showError("Could not add to cart.");
    }
  };

  const handlePriceReport = async (e) => {
    e.preventDefault();
    if (!user) return showWarning("Sign in to report an observed price.");
    if (!priceForm.observed_price) return;
    try {
      await api.post(`/products/${id}/price-reports`, {
        observed_price: Number(priceForm.observed_price),
        currency: priceForm.currency,
        store_name: product.primary_link?.platform || null,
        location_pin: priceForm.location_pin.trim() || null,
      });
      setPriceForm({ observed_price: "", currency: "INR", location_pin: "" });
      showToast("Community price report added.");
      loadProduct();
    } catch {
      showError("Could not submit price report.");
    }
  };

  if (loading) return <ProductDetailSkeleton />;
  if (!product) {
    return (
      <div className="rounded-3xl border border-surface-200 bg-white p-8 text-center">
        <p className="font-display text-lg font-bold text-surface-800">Product not found</p>
        <Link to="/discover" className="mt-3 inline-block text-sm font-semibold text-brand-700 underline">
          Back to Discover
        </Link>
      </div>
    );
  }

  const link = product.primary_link;
  const priceText = formatPrice(product.latest_observed_price, product.latest_currency || "INR");

  return (
    <div className="space-y-6">
      <div className="grid gap-6 rounded-3xl border border-surface-200 bg-white p-5 shadow-sm md:grid-cols-2 md:p-7">
        <div className="aspect-[4/3] overflow-hidden rounded-2xl bg-surface-100">
          {product.image_url ? (
            <img src={product.image_url} alt={product.title} className="h-full w-full object-cover transition-transform duration-300 hover:scale-[1.02]" />
          ) : (
            <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-brand-50 to-surface-100 text-brand-700/40">
              <Tag className="h-12 w-12" aria-hidden="true" />
              <span className="mt-2 text-xs text-surface-400">{link?.platform || "Community Find"}</span>
            </div>
          )}
        </div>

        <div className="flex flex-col">
          <div className="flex flex-wrap items-center gap-2">
            {link && (
              <span className="inline-flex items-center gap-1 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700">
                {link.platform} · {link.domain}
              </span>
            )}
            {product.category && (
              <span className="rounded-full bg-surface-100 px-3 py-1 text-xs font-medium text-surface-600">
                {product.category.name}
              </span>
            )}
          </div>

          <h1 className="mt-3 font-display text-2xl font-bold text-surface-900">{product.title}</h1>
          {product.brand && <p className="mt-1 text-sm font-medium text-surface-500">{product.brand}</p>}

          {priceText && (
            <div className="mt-4 rounded-2xl border border-success-100 bg-success-50/50 p-3.5">
              <p className="text-2xl font-bold text-success-800">{priceText}</p>
              <p className="mt-0.5 text-xs text-surface-500">{product.price_disclaimer}</p>
            </div>
          )}

          {link?.is_suspicious && (
            <div className="mt-3 flex items-start gap-2 rounded-xl border border-warning-200 bg-warning-50 p-3 text-xs text-warning-900">
              <AlertTriangle className="h-4 w-4 shrink-0 text-warning-600" aria-hidden="true" />
              <span>{link.warning_reason}</span>
            </div>
          )}

          {product.description && (
            <p className="mt-4 text-sm leading-relaxed text-surface-600">{product.description}</p>
          )}

          <p className="mt-4 text-xs text-surface-500">
            Shared by{" "}
            <Link to={`/u/${product.contributor_username}`} className="font-semibold text-brand-700 hover:underline">
              @{product.contributor_username}
            </Link>{" "}
            on {new Date(product.created_at).toLocaleDateString()}
          </p>

          <div className="mt-auto flex flex-wrap gap-2 pt-5">
            {link && (
              <button
                onClick={() => openSafeLink(product.id)}
                className="flex items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white transition-all hover:bg-brand-800"
              >
                <span>Open on {link.platform}</span>
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
            <button
              onClick={handleAddToCart}
              className="flex items-center gap-1.5 rounded-xl border border-brand-700 px-4 py-2.5 text-sm font-semibold text-brand-700 transition-all hover:bg-brand-50"
            >
              <ShoppingBag className="h-4 w-4" aria-hidden="true" />
              <span>Add to Organizer Cart</span>
            </button>
            <button
              onClick={handleSave}
              className={`flex items-center gap-1.5 rounded-xl border px-3.5 py-2.5 text-sm font-medium transition-all ${
                product.is_saved
                  ? "border-success-200 bg-success-50 text-success-800"
                  : "border-surface-200 text-surface-700 hover:bg-surface-50"
              }`}
              aria-label={product.is_saved ? "Unsave" : "Save"}
              aria-pressed={product.is_saved}
            >
              <Bookmark className={`h-4 w-4 ${product.is_saved ? "fill-success-800" : ""}`} aria-hidden="true" />
              <span>{product.saves_count}</span>
            </button>
            <button
              onClick={() => (user ? setShowCollectionModal(true) : showWarning("Sign in first."))}
              className="rounded-xl border border-surface-200 p-2.5 text-surface-700 transition-all hover:bg-surface-50"
              title="Add to collection"
              aria-label="Add to collection"
            >
              <FolderPlus className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              onClick={() => (user ? setReportTarget({ type: "product", id: product.id }) : showWarning("Sign in first."))}
              className="rounded-xl border border-surface-200 p-2.5 text-surface-500 transition-all hover:bg-surface-50 hover:text-danger-600"
              title="Report product"
              aria-label="Report product"
            >
              <Flag className="h-4 w-4" aria-hidden="true" />
            </button>
            <button
              onClick={() => {
                const url = `${window.location.origin}/products/${product.id}`;
                navigator.clipboard?.writeText(url);
                showToast("Product link copied!");
              }}
              className="rounded-xl border border-surface-200 p-2.5 text-surface-500 transition-all hover:bg-surface-50 hover:text-brand-700"
              title="Share product"
              aria-label="Share product"
            >
              <Share2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>
        </div>
      </div>

      {/* Community Price Reports */}
      <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-lg font-bold text-surface-900">
              Community Price Observations
            </h2>
            <p className="text-xs text-surface-500">
              Community reported — not independently verified. Historical observations may differ from current store prices.
            </p>
          </div>
        </div>

        {user && (
          <form onSubmit={handlePriceReport} className="mt-4 flex flex-wrap gap-2">
            <input
              type="number"
              required
              min="0.01"
              step="0.01"
              value={priceForm.observed_price}
              onChange={(e) => setPriceForm({ ...priceForm, observed_price: e.target.value })}
              placeholder="Observed price"
              className="w-36 input"
              aria-label="Observed price"
            />
            <select
              value={priceForm.currency}
              onChange={(e) => setPriceForm({ ...priceForm, currency: e.target.value })}
              className="input bg-white min-w-[100px]"
              aria-label="Currency"
            >
              <option value="INR">INR</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
              <option value="GBP">GBP</option>
            </select>
            <input
              type="text"
              value={priceForm.location_pin}
              onChange={(e) => setPriceForm({ ...priceForm, location_pin: e.target.value })}
              placeholder="PIN / City (optional)"
              className="w-40 input"
              aria-label="PIN or City"
            />
            <button
              type="submit"
              className="rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white transition-all hover:bg-brand-800"
            >
              Report Price
            </button>
          </form>
        )}

        <div className="mt-4 space-y-2">
          {product.price_reports.length === 0 ? (
            <p className="text-sm text-surface-500">No price observations submitted yet.</p>
          ) : (
            product.price_reports.map((pr) => (
              <div
                key={pr.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-surface-100 bg-surface-50 px-4 py-2.5 text-sm"
              >
                <div>
                  <span className="font-bold text-success-800">
                    {formatPrice(pr.observed_price, pr.currency)}
                  </span>{" "}
                  <span className="text-xs text-surface-500">
                    reported by @{pr.username}
                    {pr.location_pin ? ` · ${pr.location_pin}` : ""}
                  </span>
                </div>
                <span className="text-xs text-surface-400">
                  Observed {new Date(pr.observed_at).toLocaleString()}
                </span>
              </div>
            ))
          )}
        </div>
      </section>

      <SafeLinkModal linkInfo={safeLinkInfo} onClose={closeSafeLink} />
      <AddToCollectionModal
        product={showCollectionModal ? product : null}
        onClose={() => setShowCollectionModal(false)}
        onAdded={showToast}
      />
      <ReportModal
        target={reportTarget}
        onClose={() => setReportTarget(null)}
        onSubmitted={() => showToast("Report submitted.")}
      />
    </div>
  );
}