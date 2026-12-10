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
} from "lucide-react";
import api from "../api/client";
import AddToCollectionModal from "../components/AddToCollectionModal";
import { formatPrice } from "../components/ProductCard";
import ReportModal from "../components/ReportModal";
import SafeLinkModal from "../components/SafeLinkModal";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";

export default function ProductDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const [product, setProduct] = useState(null);
  const [loading, setLoading] = useState(true);
  const [priceForm, setPriceForm] = useState({ observed_price: "", currency: "INR", location_pin: "" });
  const [showCollectionModal, setShowCollectionModal] = useState(false);
  const [reportTarget, setReportTarget] = useState(null);
  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2500);
  };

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
    if (!user) return showToast("Sign in to save products.");
    const res = await api.post(`/products/${id}/save`);
    setProduct((prev) => ({ ...prev, is_saved: res.data.saved, saves_count: res.data.saves_count }));
  };

  const handleAddToCart = async () => {
    if (!user) return showToast("Sign in to add to Organizer Cart.");
    await api.post("/cart/items", { product_id: id, quantity: 1 });
    showToast("Added to your Organizer Cart!");
  };

  const handlePriceReport = async (e) => {
    e.preventDefault();
    if (!user) return showToast("Sign in to report an observed price.");
    await api.post(`/products/${id}/price-reports`, {
      observed_price: Number(priceForm.observed_price),
      currency: priceForm.currency,
      store_name: product.primary_link?.platform || null,
      location_pin: priceForm.location_pin.trim() || null,
    });
    setPriceForm({ observed_price: "", currency: "INR", location_pin: "" });
    showToast("Community price report added.");
    loadProduct();
  };

  if (loading) return <div className="h-72 animate-pulse rounded-3xl bg-stone-200/70" />;
  if (!product) {
    return (
      <div className="rounded-3xl border border-stone-200 bg-white p-8 text-center">
        <p className="font-display text-lg font-bold text-stone-800">Product not found</p>
        <Link to="/discover" className="mt-3 inline-block text-sm font-semibold text-emerald-800 underline">
          Back to Discover
        </Link>
      </div>
    );
  }

  const link = product.primary_link;
  const priceText = formatPrice(product.latest_observed_price, product.latest_currency || "INR");

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-4 top-20 z-50 rounded-xl bg-emerald-900 px-4 py-2.5 text-sm font-medium text-white shadow-lg">
          {toast}
        </div>
      )}

      <div className="grid gap-6 rounded-3xl border border-stone-200 bg-white p-5 shadow-sm md:grid-cols-2 md:p-7">
        <div className="aspect-[4/3] overflow-hidden rounded-2xl bg-stone-100">
          {product.image_url ? (
            <img src={product.image_url} alt={product.title} className="h-full w-full object-cover" />
          ) : (
            <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-emerald-50 to-stone-100 text-emerald-800/40">
              <Tag className="h-12 w-12" />
              <span className="mt-2 text-xs text-stone-400">{link?.platform || "Community Find"}</span>
            </div>
          )}
        </div>

        <div className="flex flex-col">
          <div className="flex flex-wrap items-center gap-2">
            {link && (
              <span className="rounded-full bg-emerald-50 px-3 py-1 text-xs font-semibold text-emerald-800">
                {link.platform} · {link.domain}
              </span>
            )}
            {product.category && (
              <span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-medium text-stone-600">
                {product.category.name}
              </span>
            )}
          </div>

          <h1 className="mt-3 font-display text-2xl font-bold text-stone-900">{product.title}</h1>
          {product.brand && <p className="mt-1 text-sm font-medium text-stone-500">{product.brand}</p>}

          {priceText && (
            <div className="mt-4 rounded-2xl border border-emerald-100 bg-emerald-50/50 p-3.5">
              <p className="text-2xl font-bold text-emerald-800">{priceText}</p>
              <p className="mt-0.5 text-xs text-stone-500">{product.price_disclaimer}</p>
            </div>
          )}

          {link?.is_suspicious && (
            <div className="mt-3 flex items-start gap-2 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
              <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
              <span>{link.warning_reason}</span>
            </div>
          )}

          {product.description && (
            <p className="mt-4 text-sm leading-relaxed text-stone-600">{product.description}</p>
          )}

          <p className="mt-4 text-xs text-stone-500">
            Shared by{" "}
            <Link to={`/u/${product.contributor_username}`} className="font-semibold text-emerald-800 hover:underline">
              @{product.contributor_username}
            </Link>{" "}
            on {new Date(product.created_at).toLocaleDateString()}
          </p>

          <div className="mt-auto flex flex-wrap gap-2 pt-5">
            {link && (
              <button
                onClick={() => openSafeLink(product.id)}
                className="flex items-center gap-1.5 rounded-xl bg-emerald-800 px-4 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900"
              >
                <span>Open on {link.platform}</span>
                <ExternalLink className="h-4 w-4" />
              </button>
            )}
            <button
              onClick={handleAddToCart}
              className="flex items-center gap-1.5 rounded-xl border border-emerald-800 px-4 py-2.5 text-sm font-semibold text-emerald-800 hover:bg-emerald-50"
            >
              <ShoppingBag className="h-4 w-4" />
              <span>Add to Organizer Cart</span>
            </button>
            <button
              onClick={handleSave}
              className={`flex items-center gap-1.5 rounded-xl border px-3.5 py-2.5 text-sm font-medium ${
                product.is_saved
                  ? "border-emerald-200 bg-emerald-50 text-emerald-800"
                  : "border-stone-200 text-stone-700 hover:bg-stone-50"
              }`}
            >
              <Bookmark className={`h-4 w-4 ${product.is_saved ? "fill-emerald-800" : ""}`} />
              <span>{product.saves_count}</span>
            </button>
            <button
              onClick={() => (user ? setShowCollectionModal(true) : showToast("Sign in first."))}
              className="rounded-xl border border-stone-200 p-2.5 text-stone-700 hover:bg-stone-50"
              title="Add to collection"
            >
              <FolderPlus className="h-4 w-4" />
            </button>
            <button
              onClick={() => (user ? setReportTarget({ type: "product", id: product.id }) : showToast("Sign in first."))}
              className="rounded-xl border border-stone-200 p-2.5 text-stone-500 hover:bg-stone-50 hover:text-rose-600"
              title="Report product"
            >
              <Flag className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>

      {/* Community Price Reports */}
      <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <div>
            <h2 className="font-display text-lg font-bold text-stone-900">
              Community Price Observations
            </h2>
            <p className="text-xs text-stone-500">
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
              className="w-36 rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
            />
            <select
              value={priceForm.currency}
              onChange={(e) => setPriceForm({ ...priceForm, currency: e.target.value })}
              className="rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm"
            >
              <option value="INR">INR</option>
              <option value="USD">USD</option>
              <option value="EUR">EUR</option>
            </select>
            <input
              type="text"
              value={priceForm.location_pin}
              onChange={(e) => setPriceForm({ ...priceForm, location_pin: e.target.value })}
              placeholder="PIN / City (optional)"
              className="w-40 rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
            />
            <button
              type="submit"
              className="rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
            >
              Report Price
            </button>
          </form>
        )}

        <div className="mt-4 space-y-2">
          {product.price_reports.length === 0 ? (
            <p className="text-sm text-stone-500">No price observations submitted yet.</p>
          ) : (
            product.price_reports.map((pr) => (
              <div
                key={pr.id}
                className="flex flex-wrap items-center justify-between gap-2 rounded-xl border border-stone-100 bg-stone-50 px-4 py-2.5 text-sm"
              >
                <div>
                  <span className="font-bold text-emerald-800">
                    {formatPrice(pr.observed_price, pr.currency)}
                  </span>{" "}
                  <span className="text-xs text-stone-500">
                    reported by @{pr.username}
                    {pr.location_pin ? ` · ${pr.location_pin}` : ""}
                  </span>
                </div>
                <span className="text-xs text-stone-400">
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
