import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { BadgeCheck, ExternalLink, PlusCircle, Scale, Search } from "lucide-react";
import api from "../api/client";
import { formatPrice } from "../components/ProductCard";
import { useAuth } from "../context/AuthContext";
import { useUserLocation } from "../hooks/useUserLocation";
import { useToast } from "../context/ToastContext";

const PLATFORMS = [
  "Blinkit",
  "Zepto",
  "Swiggy Instamart",
  "Flipkart Minutes",
  "Amazon Now",
  "BigBasket Now",
  "BigBasket",
  "Amazon India",
  "Flipkart",
  "Myntra",
  "Other Store",
];

export default function ComparePage() {
  const { id } = useParams();
  const navigate = useNavigate();
  const { user } = useAuth();
  const { location: userLocation } = useUserLocation();
  const { success: showToast, error: showError, warning: showWarning } = useToast();
  const [products, setProducts] = useState([]);
  const [comparison, setComparison] = useState(null);
  const [loading, setLoading] = useState(true);
  const [locationFilter, setLocationFilter] = useState(() => userLocation.pin || userLocation.city || "");
  const [form, setForm] = useState({
    url: "",
    platform: "Zepto",
    price: "",
    delivery_fee: "0",
    handling_fee: "0",
    location: "",
  });

  useEffect(() => {
    api.get("/products?limit=40").then((res) => setProducts(res.data)).catch(() => {});
  }, []);

  const loadComparison = useCallback(async () => {
    if (!id) {
      setComparison(null);
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const params = locationFilter.trim() ? { location: locationFilter.trim() } : {};
      const res = await api.get(`/products/${id}/compare`, { params });
      setComparison(res.data);
    } catch {
      setComparison(null);
    } finally {
      setLoading(false);
    }
  }, [id, locationFilter]);

  useEffect(() => {
    loadComparison();
  }, [loadComparison]);

  const handleAddListing = async (e) => {
    e.preventDefault();
    if (!user) return showWarning("Sign in to submit a store price.");
    try {
      const res = await api.post("/deals/submit", {
        product_id: id,
        url: form.url.trim(),
        platform: form.platform,
        price: Number(form.price),
        delivery_fee: Number(form.delivery_fee || 0),
        handling_fee: Number(form.handling_fee || 0),
        location: form.location.trim() || null,
      });
      setForm({ url: "", platform: "Zepto", price: "", delivery_fee: "0", handling_fee: "0", location: "" });
      showToast(
        res.data.deal_qualified
          ? "Store listing verified & cheapest deal updated!"
          : "Price observation submitted for verification."
      );
      loadComparison();
    } catch (err) {
      showError(err.response?.data?.detail || "Could not submit listing.");
    }
  };

  return (
    <div className="space-y-6">
      <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700">
              <Scale className="h-3.5 w-3.5" aria-hidden="true" /> Cross-Platform Price Comparison
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold text-surface-900">
              {comparison ? comparison.title : "Compare Store Prices"}
            </h1>
            <p className="mt-1 text-sm text-surface-500">
              Compare verified listings across checked stores with delivery & handling fees included.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              value={locationFilter}
              onChange={(e) => setLocationFilter(e.target.value)}
              placeholder="Filter by PIN / Area..."
              className="input min-w-[180px]"
            />
            <select
              value={id || ""}
              onChange={(e) => e.target.value && navigate(`/products/${e.target.value}/compare`)}
              className="input bg-white min-w-[220px]"
            >
              <option value="">Select a product to compare...</option>
              {products.map((p) => (
                <option key={p.id} value={p.id}>
                  {p.title}
                </option>
              ))}
            </select>
          </div>
        </div>
      </section>

      {loading ? (
        <div className="h-48 animate-pulse rounded-3xl bg-surface-200/70" />
      ) : !comparison ? (
        <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center">
          <Scale className="mx-auto h-9 w-9 text-brand-700/50" aria-hidden="true" />
          <p className="mt-2 font-display text-lg font-bold text-surface-900">
            Choose a product above to compare across stores
          </p>
          <p className="mt-1 text-sm text-surface-500">
            Or share a new product link to start comparing prices across Blinkit, Zepto, Instamart, BigBasket, Amazon India, and Flipkart.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Verified Comparable Listings */}
          <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
            <h2 className="font-display text-lg font-bold text-surface-900">
              Verified Comparable Listings ({comparison.verified_listings.length})
            </h2>
            {comparison.verified_listings.length === 0 ? (
              <p className="mt-2 text-sm text-surface-500">
                No verified listings yet for this product. Submit prices below or confirm pending observations on Hot Deals.
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                {comparison.verified_listings.map((lst, idx) => (
                  <div
                    key={lst.listing_id}
                    className={`flex flex-col justify-between gap-3 rounded-2xl border p-4 sm:flex-row sm:items-center ${
                      idx === 0 ? "border-brand-700 bg-brand-50" : "border-surface-200"
                    }`}
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-display text-base font-bold text-surface-900">
                          {lst.platform}
                        </span>
                        {lst.service_type === "quick_commerce" && (
                          <span className="rounded-full bg-warning-50 px-2 py-0.5 text-[10px] font-semibold text-warning-800">
                            Quick Commerce
                          </span>
                        )}
                        {lst.location_matched && (
                          <span className="rounded-full bg-brand-50 px-2 py-0.5 text-[10px] font-semibold text-brand-700">
                            Matches PIN
                          </span>
                        )}
                        {idx === 0 && comparison.verified_listings.length > 1 && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-brand-700 px-2.5 py-0.5 text-[11px] font-semibold text-white">
                            <BadgeCheck className="h-3 w-3" aria-hidden="true" /> Cheapest among checked stores
                          </span>
                        )}
                        <span className="rounded-full bg-surface-100 px-2.5 py-0.5 text-[11px] font-medium text-surface-600">
                          {lst.verification_status}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-surface-500">
                        Base: {formatPrice(lst.price, lst.currency)} · Delivery: {formatPrice(lst.delivery_fee, lst.currency)} · Handling: {formatPrice(lst.handling_fee, lst.currency)}
                        {lst.location ? ` · Area: ${lst.location}` : ""}
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-lg font-bold text-brand-700">
                        {formatPrice(lst.effective_price, lst.currency)}
                      </span>
                      <a
                        href={lst.original_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-xl bg-brand-700 px-3.5 py-2 text-xs font-semibold text-white transition-colors hover:bg-brand-800"
                      >
                        <span>Visit Store</span>
                        <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                      </a>
                    </div>
                  </div>
                ))}
              </div>
            )}
          </section>

          {/* Add Store Price for Comparison */}
          <form
            onSubmit={handleAddListing}
            className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm space-y-4"
          >
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-surface-900">
              <PlusCircle className="h-5 w-5 text-brand-700" aria-hidden="true" />
              <span>Add Another Store Price to Compare</span>
            </h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <select
                value={form.platform}
                onChange={(e) => setForm({ ...form, platform: e.target.value })}
                className="input bg-white"
              >
                {PLATFORMS.map((pl) => (
                  <option key={pl} value={pl}>
                    {pl}
                  </option>
                ))}
              </select>
              <input
                type="url"
                required
                value={form.url}
                onChange={(e) => setForm({ ...form, url: e.target.value })}
                placeholder="Store product URL *"
                className="sm:col-span-2 input"
              />
              <input
                type="number"
                required
                min="0.01"
                step="0.01"
                value={form.price}
                onChange={(e) => setForm({ ...form, price: e.target.value })}
                placeholder="Price (₹) *"
                className="input"
              />
              <input
                type="number"
                min="0"
                step="0.01"
                value={form.delivery_fee}
                onChange={(e) => setForm({ ...form, delivery_fee: e.target.value })}
                placeholder="Delivery fee (₹)"
                className="input"
              />
              <input
                type="text"
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                placeholder="PIN / Area (optional)"
                className="input"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-brand-800"
            >
              Submit Store Price
            </button>
          </form>

          {/* External Search Links (Clearly labeled as search links, not verified listings) */}
          {comparison.external_search_links.length > 0 && (
            <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
              <h2 className="flex items-center gap-2 font-display text-base font-bold text-surface-900">
                <Search className="h-4 w-4 text-brand-700" aria-hidden="true" />
                <span>Check Other Platforms (External Search Links)</span>
              </h2>
              <p className="mt-1 text-xs text-surface-500">
                These platforms have not been verified for this product yet. Links open store search directly.
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {comparison.external_search_links.map((sl) => (
                  <a
                    key={sl.platform}
                    href={sl.search_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-surface-200 bg-surface-50 px-3.5 py-2 text-xs font-semibold text-surface-900 transition-colors hover:border-brand-700 hover:bg-brand-50"
                  >
                    <span>Search {sl.platform}</span>
                    <ExternalLink className="h-3.5 w-3.5" aria-hidden="true" />
                  </a>
                ))}
              </div>
            </section>
          )}

          {/* Alternative Products (Different Brands) */}
          {comparison.alternative_products.length > 0 && (
            <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
              <h2 className="font-display text-base font-bold text-surface-900">
                Alternative Products (Different Brands)
              </h2>
              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                {comparison.alternative_products.map((alt) => (
                  <Link
                    key={alt.product_id}
                    to={`/products/${alt.product_id}/compare`}
                    className="rounded-2xl border border-surface-200 p-3.5 transition-colors hover:border-brand-700 hover:shadow-md"
                  >
                    <p className="font-semibold text-sm text-surface-900 line-clamp-1">{alt.title}</p>
                    <p className="mt-0.5 text-xs text-surface-500">
                      {alt.brand || "Alternative"} {alt.pack_size ? `· ${alt.pack_size}` : ""}
                    </p>
                  </Link>
                ))}
              </div>
            </section>
          )}
        </div>
      )}
    </div>
  );
}