import { useEffect, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  AlertTriangle,
  ArrowLeft,
  Award,
  CheckCircle2,
  Clock,
  ExternalLink,
  Link2,
  Loader2,
  MapPin,
  MessageSquareText,
  Search,
  Send,
  ShieldCheck,
  Sparkles,
  Store,
  XCircle,
} from "lucide-react";
import api from "../api/client";
import SafeLinkModal from "../components/SafeLinkModal";
import { useSafeLink } from "../hooks/useSafeLink";
import { useUserLocation } from "../hooks/useUserLocation";

const PROGRESS_STAGES = [
  { key: "understanding_search", label: "Understanding your search" },
  { key: "identifying_product", label: "Identifying the product" },
  { key: "searching_platforms", label: "Searching available platforms" },
  { key: "matching_products", label: "Matching equivalent products" },
  { key: "verifying_prices", label: "Verifying prices" },
  { key: "comparing_prices", label: "Comparing final prices" },
  { key: "preparing_results", label: "Preparing results" },
];

const FOLLOWUP_CHIPS = [
  "Why is this the cheapest?",
  "Show only Blinkit and Zepto",
  "Find alternatives",
  "Compare a different quantity",
  "Show products under ₹500",
];

const STATUS_BADGE_MAP = {
  completed: { label: "Completed", cls: "text-emerald-800 bg-emerald-50" },
  partially_completed: { label: "Partially completed", cls: "text-amber-800 bg-amber-50" },
  no_results: { label: "No results", cls: "text-stone-700 bg-stone-100" },
  failed: { label: "Failed", cls: "text-red-700 bg-red-50" },
};

function formatMoney(amount, currency = "INR") {
  if (amount === null || amount === undefined || Number.isNaN(Number(amount))) return "Unavailable";
  const symbol = currency === "INR" ? "₹" : `${currency} `;
  return `${symbol}${Number(amount).toLocaleString("en-IN", { maximumFractionDigits: 2 })}`;
}

export default function SearchResultsPage() {
  const [searchParams] = useSearchParams();
  const navigate = useNavigate();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const { location: userLocation } = useUserLocation();
  const detectedLocationText = userLocation.pin || userLocation.city || "";

  const initialQuery = searchParams.get("q") || "";
  const initialId = searchParams.get("id") || "";

  const [queryInput, setQueryInput] = useState(initialQuery);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [data, setData] = useState(null);
  const [followUpInput, setFollowUpInput] = useState("");
  const [followUpLoading, setFollowUpLoading] = useState(false);
  const [followUpReply, setFollowUpReply] = useState("");

  useEffect(() => {
    setQueryInput(initialQuery);
    setFollowUpReply("");
    let cancelled = false;

    async function runSearch() {
      if (!initialQuery.trim() && !initialId.trim()) {
        setLoading(false);
        setData(null);
        return;
      }
      setLoading(true);
      setError("");
      try {
        let res;
        if (initialId.trim() && !initialQuery.trim()) {
          res = await api.get(`/search/${encodeURIComponent(initialId.trim())}/results`);
        } else {
          const isUrl = /^https?:\/\//i.test(initialQuery.trim());
          res = isUrl
            ? await api.post("/search/url", {
                url: initialQuery.trim(),
                location: detectedLocationText || null,
              })
            : await api.post("/search/ai", {
                query: initialQuery.trim(),
                location: detectedLocationText || null,
              });
        }
        if (!cancelled) {
          setData(res.data);
        }
      } catch (err) {
        if (!cancelled) {
          setError(err?.response?.data?.detail || "Unable to complete AI product search right now.");
          setData(null);
        }
      } finally {
        if (!cancelled) setLoading(false);
      }
    }

    runSearch();
    return () => {
      cancelled = true;
    };
  }, [initialQuery, initialId, detectedLocationText]);

  const handleNewSearch = (e) => {
    e.preventDefault();
    const q = queryInput.trim();
    if (!q) return;
    navigate(`/search?q=${encodeURIComponent(q)}`);
  };

  const handleFollowUp = async (messageText) => {
    const msg = (messageText ?? followUpInput).trim();
    if (!msg || !data?.search_id) return;
    setFollowUpLoading(true);
    try {
      const res = await api.post(`/search/${data.search_id}/follow-up`, { message: msg });
      setFollowUpReply(res.data.reply);
      if (res.data.results) {
        setData((prev) => ({ ...prev, ...res.data.results }));
      }
      if (!messageText) setFollowUpInput("");
    } catch (err) {
      setFollowUpReply(err?.response?.data?.detail || "Could not process follow-up question.");
    } finally {
      setFollowUpLoading(false);
    }
  };

  const identified = data?.identified_product || {};
  const verifiedListings = data?.verified_listings || [];
  const pendingListings = data?.pending_listings || [];
  const discoveryProducts = data?.discovery_products || [];
  const alternatives = data?.alternatives || [];
  const platformStatuses = data?.platform_statuses || [];
  const uncheckedPlatforms = data?.unchecked_platforms || [];
  const locationValidation = data?.location_validation || null;
  const lowest = data?.lowest_verified_price || null;
  const stages = data?.stages || [];
  const statusInfo = STATUS_BADGE_MAP[data?.status] || { label: data?.status || "Unknown", cls: "text-stone-700 bg-stone-100" };

  return (
    <div className="space-y-6">
      {/* Top Back + Search Bar */}
      <section className="rounded-3xl border border-stone-200 bg-white p-4 shadow-sm sm:p-5">
        <div className="mb-3 flex items-center justify-between gap-2">
          <Link
            to="/"
            className="inline-flex items-center gap-1.5 text-xs font-semibold text-emerald-900 hover:underline"
          >
            <ArrowLeft className="h-3.5 w-3.5" /> Back to Home
          </Link>
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-semibold text-emerald-800">
            <Sparkles className="h-3.5 w-3.5" /> AI Smart Search
          </span>
        </div>

        <form onSubmit={handleNewSearch} className="flex flex-col gap-2 sm:flex-row">
          <div className="relative flex-1">
            {/^https?:\/\//i.test(queryInput.trim()) ? (
              <Link2 className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-emerald-700" />
            ) : (
              <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
            )}
            <input
              type="text"
              name="search"
              value={queryInput}
              onChange={(e) => setQueryInput(e.target.value)}
              placeholder="Search any product or paste a shopping link..."
              className="w-full rounded-2xl border border-stone-200 bg-[#FAF8F5] py-3 pl-10 pr-4 text-sm text-stone-900 outline-none focus:border-emerald-700 focus:bg-white"
            />
          </div>
          <button
            type="submit"
            disabled={!queryInput.trim() || loading}
            className="inline-flex items-center justify-center gap-2 rounded-2xl bg-[#075B46] px-5 py-3 text-sm font-semibold text-white transition hover:bg-emerald-950 disabled:opacity-50"
          >
            {loading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Search className="h-4 w-4" />}
            <span>Compare Prices</span>
          </button>
        </form>
      </section>

      {/* Search Progress UI */}
      {loading && (
        <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
          <div className="flex items-center gap-2 text-sm font-semibold text-emerald-900">
            <Loader2 className="h-4 w-4 animate-spin" />
            <span>Running AI-orchestrated multi-platform check...</span>
          </div>
          <div className="mt-4 grid gap-2 sm:grid-cols-2 lg:grid-cols-4">
            {PROGRESS_STAGES.map((stage) => (
              <div
                key={stage.key}
                className="flex items-center gap-2 rounded-xl border border-stone-100 bg-[#FAF8F5] px-3 py-2 text-xs text-stone-600"
              >
                <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-emerald-700" />
                <span>{stage.label}</span>
              </div>
            ))}
          </div>
          <div className="mt-5 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {[1, 2, 3].map((n) => (
              <div key={n} className="h-48 animate-pulse rounded-2xl bg-stone-100" />
            ))}
          </div>
        </section>
      )}

      {!loading && error && (
        <section className="rounded-3xl border border-red-200 bg-red-50 p-6 text-sm text-red-800">
          <p className="font-semibold">{error}</p>
        </section>
      )}

      {!loading && !error && !data && (
        <section className="rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-sm">
          <Search className="mx-auto h-8 w-8 text-stone-300" />
          <h2 className="mt-3 text-lg font-semibold text-stone-900">Search any product or paste a link</h2>
          <p className="mt-1 text-sm text-stone-500">
            Enter a product name or shopping URL above to compare verified prices across platforms.
          </p>
        </section>
      )}

      {!loading && data && (
        <>
          {/* AI-Understood Product Header */}
          <section className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
            <div className="flex flex-wrap items-start justify-between gap-4">
              <div>
                <p className="text-xs font-semibold uppercase tracking-wide text-stone-400">
                  Search Query: &ldquo;{data.query}&rdquo;
                </p>
                <h1 className="mt-1 font-display text-2xl font-bold text-stone-900">
                  {identified.product_name || data.query}
                </h1>
                <div className="mt-2 flex flex-wrap gap-2 text-xs">
                  {identified.brand && (
                    <span className="rounded-full bg-stone-100 px-2.5 py-1 font-medium text-stone-700">
                      Brand: {identified.brand}
                    </span>
                  )}
                  {identified.quantity && (
                    <span className="rounded-full bg-stone-100 px-2.5 py-1 font-medium text-stone-700">
                      Quantity: {identified.quantity}
                    </span>
                  )}
                  {identified.variant && (
                    <span className="rounded-full bg-stone-100 px-2.5 py-1 font-medium text-stone-700">
                      Variant: {identified.variant}
                    </span>
                  )}
                  <span className="rounded-full bg-emerald-50 px-2.5 py-1 font-semibold text-emerald-800">
                    {data.checked_platforms_count || 0} platform(s) with real listings
                  </span>
                  {(data.location || userLocation.label) && (
                    <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2.5 py-1 font-medium text-stone-700">
                      <MapPin className="h-3 w-3 text-emerald-700" />
                      {data.location || userLocation.label}
                    </span>
                  )}
                </div>
              </div>
              <div className="text-right text-xs text-stone-500">
                <div className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 font-semibold ${statusInfo.cls}`}>
                  {data.status === "completed" ? (
                    <CheckCircle2 className="h-3.5 w-3.5" />
                  ) : data.status === "partially_completed" ? (
                    <AlertTriangle className="h-3.5 w-3.5" />
                  ) : (
                    <XCircle className="h-3.5 w-3.5" />
                  )}
                  <span>Status: {statusInfo.label}</span>
                </div>
                {data.last_verified_at && (
                  <div className="mt-1 flex items-center justify-end gap-1">
                    <Clock className="h-3 w-3" />
                    Checked {new Date(data.last_verified_at).toLocaleString()}
                  </div>
                )}
              </div>
            </div>

            {locationValidation && (!locationValidation.valid || !locationValidation.specified) && (
              <div className="mt-3 flex items-center gap-2 rounded-2xl border border-amber-200 bg-amber-50/70 px-3.5 py-2 text-xs text-amber-900">
                <MapPin className="h-3.5 w-3.5 shrink-0" />
                <span>{locationValidation.message}</span>
              </div>
            )}

            {stages.length > 0 && (
              <div className="mt-4 flex flex-wrap gap-1.5 border-t border-stone-100 pt-3">
                {stages.map((st) => (
                  <span
                    key={st.key}
                    title={st.detail || ""}
                    className={`inline-flex items-center gap-1 rounded-full px-2.5 py-1 text-[11px] font-medium ${
                      st.status === "completed"
                        ? "bg-emerald-50 text-emerald-800"
                        : st.status === "partially_completed"
                        ? "bg-amber-50 text-amber-800"
                        : st.status === "failed"
                        ? "bg-red-50 text-red-700"
                        : "bg-stone-100 text-stone-600"
                    }`}
                  >
                    {st.status === "completed" ? (
                      <CheckCircle2 className="h-3 w-3" />
                    ) : st.status === "partially_completed" ? (
                      <AlertTriangle className="h-3 w-3" />
                    ) : (
                      <XCircle className="h-3 w-3" />
                    )}
                    {st.label}
                  </span>
                ))}
              </div>
            )}
          </section>

          {/* LOWEST VERIFIED PRICE HIGHLIGHT */}
          {lowest && (
            <section className="rounded-3xl border-2 border-[#075B46] bg-gradient-to-r from-[#075B46] to-emerald-900 p-5 text-white shadow-md sm:p-6">
              <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
                <div className="flex items-start gap-4">
                  {lowest.image_url ? (
                    <img
                      src={lowest.image_url}
                      alt={lowest.product_name}
                      className="h-20 w-20 rounded-2xl border border-white/20 bg-white object-cover"
                    />
                  ) : (
                    <div className="flex h-20 w-20 items-center justify-center rounded-2xl bg-white/10">
                      <Award className="h-8 w-8 text-[#D6B878]" />
                    </div>
                  )}
                  <div>
                    <span className="inline-flex items-center gap-1 rounded-full bg-[#D6B878] px-3 py-0.5 text-[11px] font-bold uppercase tracking-wider text-stone-900">
                      <Award className="h-3.5 w-3.5" /> LOWEST VERIFIED PRICE
                    </span>
                    <div className="mt-2 flex items-baseline gap-3">
                      <span className="text-3xl font-extrabold">
                        {formatMoney(lowest.effective_price, lowest.currency)}
                      </span>
                      <span className="text-sm font-medium text-emerald-100">on {lowest.platform}</span>
                    </div>
                    <p className="mt-1 text-xs text-emerald-100">
                      Save {formatMoney(lowest.savings_amount, lowest.currency)}
                      {lowest.savings_percentage ? ` (${lowest.savings_percentage}% lower)` : ""} vs{" "}
                      {lowest.runner_up_platform} ({formatMoney(lowest.runner_up_price, lowest.currency)})
                    </p>
                    <p className="mt-1 text-xs font-semibold text-[#D6B878]">{lowest.label}</p>
                  </div>
                </div>
                {lowest.original_url && (
                  <button
                    type="button"
                    onClick={() => openSafeLink(lowest.original_url, lowest.platform)}
                    className="inline-flex shrink-0 items-center justify-center gap-2 rounded-2xl bg-white px-5 py-3 text-sm font-bold text-[#075B46] shadow-sm transition hover:bg-[#FAF8F5]"
                  >
                    <span>View Product</span>
                    <ExternalLink className="h-4 w-4" />
                  </button>
                )}
              </div>
            </section>
          )}

          {/* Broad Category Product Discovery */}
          {data.search_mode === "broad" && discoveryProducts.length > 0 && (
            <section className="space-y-3">
              <div>
                <h2 className="font-display text-lg font-bold text-stone-900">
                  Product Discovery ({discoveryProducts.length} matching products)
                </h2>
                <p className="text-xs text-stone-500">
                  Broad search across brands, variants, and pack sizes — select or search a specific variant to compare exact prices.
                </p>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {discoveryProducts.map((item) => (
                  <article
                    key={item.product_id}
                    className="flex flex-col justify-between rounded-3xl border border-stone-200 bg-white p-4 shadow-sm"
                  >
                    <div>
                      <span className="inline-block rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold text-emerald-900">
                        {item.platform || "Community"} · {item.verification_status}
                      </span>
                      <h3 className="mt-2 line-clamp-2 text-sm font-semibold text-stone-900">{item.product_name}</h3>
                      <p className="mt-0.5 text-xs text-stone-500">
                        {[item.brand, item.quantity, item.variant].filter(Boolean).join(" • ")}
                      </p>
                      <p className="mt-2 text-lg font-bold text-stone-900">
                        {formatMoney(item.effective_price, item.currency)}
                      </p>
                    </div>
                    <div className="mt-3 flex gap-2">
                      <button
                        type="button"
                        onClick={() => navigate(`/search?q=${encodeURIComponent(item.product_name)}`)}
                        className="flex-1 rounded-xl bg-[#075B46] px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-950"
                      >
                        Compare Exact Prices
                      </button>
                      {item.original_url && (
                        <button
                          type="button"
                          onClick={() => openSafeLink(item.original_url, item.platform || "Store")}
                          className="rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
                          title="Open store link"
                        >
                          <ExternalLink className="h-3.5 w-3.5" />
                        </button>
                      )}
                    </div>
                  </article>
                ))}
              </div>
            </section>
          )}

          {/* Verified Platform Comparison Cards */}
          <section className="space-y-3">
            <h2 className="font-display text-lg font-bold text-stone-900">
              Platform Price Comparison ({verifiedListings.length} verified)
            </h2>

            {verifiedListings.length === 0 ? (
              <div className="rounded-3xl border border-stone-200 bg-white p-6 text-sm text-stone-600 shadow-sm">
                <p className="font-semibold text-stone-900">
                  {data.empty_reason || "No fresh verified multi-platform listings found yet."}
                </p>
                <p className="mt-2">
                  Use the direct platform search links below or{" "}
                  <Link to="/share" className="font-semibold text-emerald-800 underline">
                    submit a product URL &amp; price observation
                  </Link>{" "}
                  or{" "}
                  <Link to="/compare" className="font-semibold text-emerald-800 underline">
                    add store prices on Compare
                  </Link>
                  .
                </p>
              </div>
            ) : (
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {verifiedListings.map((card, idx) => (
                  <article
                    key={card.listing_id || `${card.platform}-${idx}`}
                    className={`flex flex-col justify-between rounded-3xl border bg-white p-4 shadow-sm transition hover:shadow-md ${
                      lowest && card.platform === lowest.platform
                        ? "border-emerald-700 ring-1 ring-emerald-700/20"
                        : "border-stone-200"
                    }`}
                  >
                    <div>
                      <div className="flex items-start justify-between gap-2">
                        <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-bold text-emerald-900">
                          <Store className="h-3.5 w-3.5" /> {card.platform}
                        </span>
                        <span className="inline-flex items-center gap-1 rounded-full bg-stone-100 px-2 py-0.5 text-[11px] font-medium text-stone-700">
                          <ShieldCheck className="h-3 w-3 text-emerald-700" /> {card.verification_status}
                        </span>
                      </div>

                      <div className="mt-3 flex gap-3">
                        {card.image_url ? (
                          <img
                            src={card.image_url}
                            alt={card.product_name}
                            className="h-16 w-16 shrink-0 rounded-xl border border-stone-100 object-cover"
                          />
                        ) : (
                          <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-xl bg-stone-100 text-stone-400">
                            <Store className="h-6 w-6" />
                          </div>
                        )}
                        <div className="min-w-0">
                          <h3 className="line-clamp-2 text-sm font-semibold text-stone-900">{card.product_name}</h3>
                          <p className="mt-0.5 text-xs text-stone-500">
                            {[card.brand, card.quantity].filter(Boolean).join(" • ")}
                          </p>
                        </div>
                      </div>

                      <div className="mt-4 rounded-2xl bg-[#FAF8F5] p-3">
                        <div className="flex items-baseline justify-between">
                          <span className="text-xs text-stone-500">Effective Price</span>
                          <span className="text-xl font-extrabold text-stone-900">
                            {formatMoney(card.effective_price, card.currency)}
                          </span>
                        </div>
                        <div className="mt-1 flex flex-wrap items-center justify-between gap-2 text-xs text-stone-500">
                          <span>Selling: {formatMoney(card.price, card.currency)}</span>
                          {card.mrp && (
                            <span className="line-through">MRP: {formatMoney(card.mrp, card.currency)}</span>
                          )}
                          {card.discount_percentage && (
                            <span className="font-semibold text-emerald-700">{card.discount_percentage}% off</span>
                          )}
                        </div>
                        {(card.delivery_fee !== null || card.handling_fee !== null) && (
                          <p className="mt-1 text-[11px] text-stone-500">
                            Fees: Delivery {formatMoney(card.delivery_fee ?? 0, card.currency)}
                            {card.handling_fee ? ` + Handling ${formatMoney(card.handling_fee, card.currency)}` : ""}
                          </p>
                        )}
                      </div>

                      <div className="mt-2.5 flex items-center justify-between text-[11px] text-stone-500">
                        <span>Availability: {card.availability}</span>
                        {card.observed_at && (
                          <span>Checked {new Date(card.observed_at).toLocaleDateString()}</span>
                        )}
                      </div>
                    </div>

                    {card.original_url && (
                      <button
                        type="button"
                        onClick={() => openSafeLink(card.original_url, card.platform)}
                        className="mt-4 inline-flex w-full items-center justify-center gap-1.5 rounded-2xl bg-[#075B46] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-emerald-950"
                      >
                        <span>View Product</span>
                        <ExternalLink className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </article>
                ))}
              </div>
            )}
          </section>

          {/* Pending / Stale Observations */}
          {pendingListings.length > 0 && (
            <section className="space-y-3">
              <h2 className="flex items-center gap-2 font-display text-base font-bold text-stone-800">
                <AlertTriangle className="h-4 w-4 text-amber-600" />
                Unverified or Stale Observations ({pendingListings.length})
              </h2>
              <div className="grid gap-3 sm:grid-cols-2 lg:grid-cols-3">
                {pendingListings.map((card, idx) => (
                  <div
                    key={card.listing_id || idx}
                    className="rounded-2xl border border-amber-200 bg-amber-50/50 p-4 text-xs text-stone-700"
                  >
                    <div className="flex items-center justify-between font-semibold">
                      <span>{card.platform}</span>
                      <span className="rounded-full bg-amber-100 px-2 py-0.5 text-[11px] text-amber-900">
                        {card.is_fresh ? card.verification_status : "Stale / Unverified"}
                      </span>
                    </div>
                    <p className="mt-1 text-base font-bold text-stone-900">
                      {formatMoney(card.effective_price, card.currency)}
                    </p>
                    {card.original_url && (
                      <button
                        type="button"
                        onClick={() => openSafeLink(card.original_url, card.platform)}
                        className="mt-2 inline-flex items-center gap-1 font-semibold text-emerald-900 underline"
                      >
                        View Product <ExternalLink className="h-3 w-3" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
            </section>
          )}

          {/* Cheaper Alternatives */}
          {alternatives.length > 0 && (
            <section className="space-y-3">
              <div>
                <h2 className="font-display text-lg font-bold text-stone-900">Cheaper Alternatives</h2>
                <p className="text-xs text-stone-500">
                  Different brands or pack sizes — not identical products and excluded from exact-match lowest price.
                </p>
              </div>
              <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
                {alternatives.map((alt) => (
                  <article
                    key={alt.product_id}
                    className="flex flex-col justify-between rounded-3xl border border-stone-200 bg-white p-4 shadow-sm"
                  >
                    <div>
                      <span className="inline-block rounded-full bg-stone-100 px-2.5 py-0.5 text-[11px] font-semibold text-stone-700">
                        Alternative • {alt.platform || "Community"}
                      </span>
                      <h3 className="mt-2 line-clamp-2 text-sm font-semibold text-stone-900">{alt.product_name}</h3>
                      <p className="mt-0.5 text-xs text-stone-500">
                        {[alt.brand, alt.quantity].filter(Boolean).join(" • ")}
                      </p>
                      <p className="mt-2 text-lg font-bold text-stone-900">
                        {formatMoney(alt.effective_price, alt.currency)}
                      </p>
                      <p className="mt-1 text-[11px] text-stone-500">{alt.reason}</p>
                    </div>
                    {alt.original_url && (
                      <button
                        type="button"
                        onClick={() => openSafeLink(alt.original_url, alt.platform || "Store")}
                        className="mt-3 inline-flex items-center justify-center gap-1.5 rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-800 hover:bg-stone-50"
                      >
                        <span>View Product</span>
                        <ExternalLink className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </article>
                ))}
              </div>
            </section>
          )}

          {/* Follow-Up AI Assistant */}
          <section className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
            <div className="flex items-center gap-2 text-sm font-bold text-stone-900">
              <MessageSquareText className="h-4 w-4 text-[#075B46]" />
              <span>Ask a follow-up question</span>
            </div>
            <div className="mt-2.5 flex flex-wrap gap-2">
              {FOLLOWUP_CHIPS.map((chip) => (
                <button
                  key={chip}
                  type="button"
                  onClick={() => handleFollowUp(chip)}
                  disabled={followUpLoading}
                  className="rounded-full border border-stone-200 bg-[#FAF8F5] px-3 py-1 text-xs font-medium text-stone-700 transition hover:border-emerald-700/40 hover:text-emerald-900"
                >
                  {chip}
                </button>
              ))}
            </div>
            <form
              onSubmit={(e) => {
                e.preventDefault();
                handleFollowUp();
              }}
              className="mt-3 flex gap-2"
            >
              <input
                type="text"
                value={followUpInput}
                onChange={(e) => setFollowUpInput(e.target.value)}
                placeholder="Ask why this is cheapest, filter platforms, or set a max budget..."
                className="flex-1 rounded-2xl border border-stone-200 bg-[#FAF8F5] px-4 py-2.5 text-sm outline-none focus:border-emerald-700 focus:bg-white"
              />
              <button
                type="submit"
                disabled={!followUpInput.trim() || followUpLoading}
                className="inline-flex items-center gap-1.5 rounded-2xl bg-[#075B46] px-4 py-2.5 text-sm font-semibold text-white disabled:opacity-50"
              >
                {followUpLoading ? <Loader2 className="h-4 w-4 animate-spin" /> : <Send className="h-4 w-4" />}
                <span>Ask</span>
              </button>
            </form>
            {followUpReply && (
              <div className="mt-3 rounded-2xl border border-emerald-900/15 bg-emerald-50/60 p-3.5 text-sm text-stone-800">
                {followUpReply}
              </div>
            )}
          </section>

          {/* Platform-Specific Progress & Direct Search Links */}
          {(platformStatuses.length > 0 || uncheckedPlatforms.length > 0) && (
            <section className="rounded-3xl border border-stone-200 bg-white p-5 shadow-sm">
              <h2 className="font-display text-base font-bold text-stone-900">
                Platform Search Status ({platformStatuses.length || uncheckedPlatforms.length} platforms)
              </h2>
              <p className="mt-0.5 text-xs text-stone-500">
                Real per-platform search status. We never fabricate prices when a platform restricts automated access.
              </p>
              <div className="mt-3 grid gap-2.5 sm:grid-cols-2 lg:grid-cols-3">
                {(platformStatuses.length > 0 ? platformStatuses : uncheckedPlatforms).map((p) => (
                  <div
                    key={p.platform_id}
                    className="flex items-center justify-between gap-2 rounded-2xl border border-stone-200 bg-[#FAF8F5] px-3.5 py-2.5 text-xs"
                  >
                    <div className="min-w-0">
                      <p className="font-semibold text-stone-900">{p.platform}</p>
                      <p className="truncate text-[11px] text-stone-500" title={p.reason}>
                        {p.status === "completed"
                          ? `Completed (${p.listings_count || 1} listing)`
                          : p.status === "not_accessible"
                          ? "Not accessible"
                          : p.status === "not_supported"
                          ? "Automated search unsupported"
                          : p.status === "location_unsupported"
                          ? "Location unsupported"
                          : p.status === "failed"
                          ? "Search failed"
                          : "Not checked"}
                      </p>
                    </div>
                    <button
                      type="button"
                      onClick={() => openSafeLink(p.search_url, p.platform)}
                      className="inline-flex shrink-0 items-center gap-1 rounded-full border border-stone-200 bg-white px-2.5 py-1 text-[11px] font-semibold text-stone-700 transition hover:border-emerald-700 hover:text-emerald-900"
                    >
                      <span>Search</span>
                      <ExternalLink className="h-3 w-3" />
                    </button>
                  </div>
                ))}
              </div>
            </section>
          )}
        </>
      )}

      <SafeLinkModal info={safeLinkInfo} onClose={closeSafeLink} />
    </div>
  );
}
