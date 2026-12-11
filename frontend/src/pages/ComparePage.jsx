import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { BadgeCheck, ExternalLink, PlusCircle, Scale, Search } from "lucide-react";
import api from "../api/client";
import { formatPrice } from "../components/ProductCard";
import { useAuth } from "../context/AuthContext";
import { useUserLocation } from "../hooks/useUserLocation";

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
  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2800);
  };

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
    if (!user) return showToast("Sign in to submit a store price.");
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
      showToast(err.response?.data?.detail || "Could not submit listing.");
    }
  };

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-4 top-20 z-50 rounded-xl bg-[#075B46] px-4 py-2.5 text-sm font-medium text-white shadow-lg">
          {toast}
        </div>
      )}

      <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E8EFE9] px-3 py-1 text-xs font-semibold text-[#075B46]">
              <Scale className="h-3.5 w-3.5" /> Cross-Platform Price Comparison
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold text-[#252821]">
              {comparison ? comparison.title : "Compare Store Prices"}
            </h1>
            <p className="mt-1 text-sm text-stone-500">
              Compare verified listings across checked stores with delivery & handling fees included.
            </p>
          </div>

          <div className="flex flex-wrap gap-2">
            <input
              type="text"
              value={locationFilter}
              onChange={(e) => setLocationFilter(e.target.value)}
              placeholder="Filter by PIN / Area..."
              className="rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm"
            />
            <select
              value={id || ""}
              onChange={(e) => e.target.value && navigate(`/products/${e.target.value}/compare`)}
              className="min-w-[220px] rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm text-stone-700"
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
        <div className="h-48 animate-pulse rounded-3xl bg-stone-200/70" />
      ) : !comparison ? (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <Scale className="mx-auto h-9 w-9 text-[#075B46]/50" />
          <p className="mt-2 font-display text-lg font-bold text-[#252821]">
            Choose a product above to compare across stores
          </p>
          <p className="mt-1 text-sm text-stone-500">
            Or share a new product link to start comparing prices across Blinkit, Zepto, Instamart, BigBasket, Amazon India, and Flipkart.
          </p>
        </div>
      ) : (
        <div className="space-y-6">
          {/* Verified Comparable Listings */}
          <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
            <h2 className="font-display text-lg font-bold text-[#252821]">
              Verified Comparable Listings ({comparison.verified_listings.length})
            </h2>
            {comparison.verified_listings.length === 0 ? (
              <p className="mt-2 text-sm text-stone-500">
                No verified listings yet for this product. Submit prices below or confirm pending observations on Hot Deals.
              </p>
            ) : (
              <div className="mt-4 space-y-3">
                {comparison.verified_listings.map((lst, idx) => (
                  <div
                    key={lst.listing_id}
                    className={`flex flex-col justify-between gap-3 rounded-2xl border p-4 sm:flex-row sm:items-center ${
                      idx === 0 ? "border-[#075B46] bg-[#E8EFE9]/50" : "border-stone-200"
                    }`}
                  >
                    <div>
                      <div className="flex flex-wrap items-center gap-2">
                        <span className="font-display text-base font-bold text-[#252821]">
                          {lst.platform}
                        </span>
                        {lst.service_type === "quick_commerce" && (
                          <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-800">
                            Quick Commerce
                          </span>
                        )}
                        {lst.location_matched && (
                          <span className="rounded-full bg-[#E8EFE9] px-2 py-0.5 text-[10px] font-semibold text-[#075B46]">
                            Matches PIN
                          </span>
                        )}
                        {idx === 0 && comparison.verified_listings.length > 1 && (
                          <span className="inline-flex items-center gap-1 rounded-full bg-[#075B46] px-2.5 py-0.5 text-[11px] font-semibold text-white">
                            <BadgeCheck className="h-3 w-3" /> Cheapest among checked stores
                          </span>
                        )}
                        <span className="rounded-full bg-stone-100 px-2.5 py-0.5 text-[11px] font-medium text-stone-600">
                          {lst.verification_status}
                        </span>
                      </div>
                      <p className="mt-1 text-xs text-stone-500">
                        Base: {formatPrice(lst.price, lst.currency)} · Delivery: {formatPrice(lst.delivery_fee, lst.currency)} · Handling: {formatPrice(lst.handling_fee, lst.currency)}
                        {lst.location ? ` · Area: ${lst.location}` : ""}
                      </p>
                    </div>

                    <div className="flex items-center gap-3">
                      <span className="text-lg font-bold text-[#075B46]">
                        {formatPrice(lst.effective_price, lst.currency)}
                      </span>
                      <a
                        href={lst.original_url}
                        target="_blank"
                        rel="noopener noreferrer"
                        className="inline-flex items-center gap-1 rounded-xl bg-[#075B46] px-3.5 py-2 text-xs font-semibold text-white hover:bg-[#064837]"
                      >
                        <span>Visit Store</span>
                        <ExternalLink className="h-3.5 w-3.5" />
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
            className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm space-y-4"
          >
            <h2 className="flex items-center gap-2 font-display text-lg font-bold text-[#252821]">
              <PlusCircle className="h-5 w-5 text-[#075B46]" />
              <span>Add Another Store Price to Compare</span>
            </h2>
            <div className="grid gap-3 sm:grid-cols-3">
              <select
                value={form.platform}
                onChange={(e) => setForm({ ...form, platform: e.target.value })}
                className="rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm"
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
                className="sm:col-span-2 rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
              <input
                type="number"
                required
                min="0.01"
                step="0.01"
                value={form.price}
                onChange={(e) => setForm({ ...form, price: e.target.value })}
                placeholder="Price (₹) *"
                className="rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
              <input
                type="number"
                min="0"
                step="0.01"
                value={form.delivery_fee}
                onChange={(e) => setForm({ ...form, delivery_fee: e.target.value })}
                placeholder="Delivery fee (₹)"
                className="rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
              <input
                type="text"
                value={form.location}
                onChange={(e) => setForm({ ...form, location: e.target.value })}
                placeholder="PIN / Area (optional)"
                className="rounded-xl border border-stone-200 px-3 py-2 text-sm"
              />
            </div>
            <button
              type="submit"
              className="rounded-xl bg-[#075B46] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#064837]"
            >
              Submit Store Price
            </button>
          </form>

          {/* External Search Links (Clearly labeled as search links, not verified listings) */}
          {comparison.external_search_links.length > 0 && (
            <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
              <h2 className="flex items-center gap-2 font-display text-base font-bold text-[#252821]">
                <Search className="h-4 w-4 text-[#075B46]" />
                <span>Check Other Platforms (External Search Links)</span>
              </h2>
              <p className="mt-1 text-xs text-stone-500">
                These platforms have not been verified for this product yet. Links open store search directly.
              </p>
              <div className="mt-3 flex flex-wrap gap-2">
                {comparison.external_search_links.map((sl) => (
                  <a
                    key={sl.platform}
                    href={sl.search_url}
                    target="_blank"
                    rel="noopener noreferrer"
                    className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 bg-[#F8F6F0] px-3.5 py-2 text-xs font-semibold text-[#252821] hover:border-[#075B46]"
                  >
                    <span>Search {sl.platform}</span>
                    <ExternalLink className="h-3.5 w-3.5" />
                  </a>
                ))}
              </div>
            </section>
          )}

          {/* Alternative Products (Different Brands) */}
          {comparison.alternative_products.length > 0 && (
            <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
              <h2 className="font-display text-base font-bold text-[#252821]">
                Alternative Products (Different Brands)
              </h2>
              <div className="mt-3 grid gap-3 sm:grid-cols-3">
                {comparison.alternative_products.map((alt) => (
                  <Link
                    key={alt.product_id}
                    to={`/products/${alt.product_id}/compare`}
                    className="rounded-2xl border border-stone-200 p-3.5 hover:border-[#075B46]"
                  >
                    <p className="font-semibold text-sm text-[#252821] line-clamp-1">{alt.title}</p>
                    <p className="mt-0.5 text-xs text-stone-500">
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
