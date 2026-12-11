import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BadgeCheck,
  CheckCircle2,
  Clock,
  ExternalLink,
  Flame,
  Headphones,
  Laptop,
  Scale,
  Share2,
  ShieldCheck,
  ShoppingBasket,
  Smartphone,
  Sparkles,
} from "lucide-react";
import api from "../api/client";
import { formatPrice } from "../components/ProductCard";
import { useAuth } from "../context/AuthContext";
import { useToast } from "../context/ToastContext";

const TRENDING_CHIPS = [
  "Amul Taaza 1L",
  "Maggi 70g",
  "Wireless Mouse",
  "Electric Kettle",
  "Basmati Rice 5kg",
];

const POPULAR_CATEGORIES = [
  { label: "Groceries", sub: "Blinkit & Zepto", slug: "groceries-essentials", icon: ShoppingBasket },
  { label: "Electronics", sub: "Amazon & Flipkart", slug: "electronics-gadgets", icon: Laptop },
  { label: "Mobile & Audio", sub: "Verified drops", slug: "electronics-gadgets", icon: Headphones },
  { label: "Home & Kitchen", sub: "Daily essentials", slug: "home-kitchen", icon: Smartphone },
];

const PLATFORMS = [
  "All",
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
];

function DealSkeleton() {
  return (
    <article className="flex h-full flex-col justify-between overflow-hidden rounded-2xl border border-surface-200 bg-white p-4 animate-pulse">
      <div className="space-y-3">
        <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-surface-200" />
        <div className="space-y-2">
          <div className="skeleton-title w-3/4" />
          <div className="skeleton-text w-1/2" />
        </div>
      </div>
      <div className="mt-3 border-t border-surface-100 pt-3 space-y-2">
        <div className="skeleton h-7 w-20 rounded-lg" />
        <div className="flex gap-2">
          <div className="skeleton flex-1 h-9 rounded-xl" />
          <div className="skeleton h-9 w-12 rounded-xl" />
          <div className="skeleton h-9 w-12 rounded-xl" />
        </div>
      </div>
    </article>
  );
}

function PendingSkeleton() {
  return (
    <div className="flex flex-col justify-between gap-3 rounded-2xl border border-surface-200 bg-white p-4 animate-pulse sm:flex-row sm:items-center">
      <div>
        <div className="flex flex-wrap items-center gap-2">
          <div className="skeleton h-5 w-28 rounded-full" />
          <div className="skeleton h-5 w-16 rounded-full" />
        </div>
        <div className="skeleton-title w-3/4 mt-1" />
        <div className="skeleton h-6 w-24 rounded-lg mt-0.5" />
      </div>
      <div className="flex flex-wrap items-center gap-2">
        <div className="skeleton h-8 w-28 rounded-xl" />
        <div className="skeleton h-8 w-16 rounded-xl" />
        <div className="skeleton h-8 w-16 rounded-xl" />
      </div>
    </div>
  );
}

export default function HotDealsPage() {
  const { user } = useAuth();
  const { success: showToast, error: showError, warning: showWarning } = useToast();
  const [tab, setTab] = useState("verified"); // verified | pending
  const [deals, setDeals] = useState([]);
  const [pending, setPending] = useState([]);
  const [categories, setCategories] = useState([]);
  const [category, setCategory] = useState("");
  const [platform, setPlatform] = useState("");
  const [loading, setLoading] = useState(true);

  const isMod = user && ["admin", "moderator"].includes(user.role);

  useEffect(() => {
    api.get("/products/categories").then((res) => setCategories(res.data)).catch(() => {});
  }, []);

  const loadDeals = useCallback(async () => {
    setLoading(true);
    try {
      const params = {};
      if (category) params.category = category;
      if (platform) params.platform = platform;
      const [dealsRes, pendingRes] = await Promise.all([
        api.get("/deals", { params }),
        api.get("/deals/pending"),
      ]);
      setDeals(dealsRes.data);
      setPending(pendingRes.data);
    } catch {
      setDeals([]);
      setPending([]);
    } finally {
      setLoading(false);
    }
  }, [category, platform]);

  useEffect(() => {
    loadDeals();
  }, [loadDeals]);

  const handleConfirm = async (obsId) => {
    if (!user) return showWarning("Sign in to confirm community prices.");
    try {
      const res = await api.post(`/deals/observations/${obsId}/confirm`, {});
      showToast(`Confirmed (${res.data.confirmations_count}/2 confirmations)`);
      loadDeals();
    } catch (err) {
      showError(err.response?.data?.detail || "Could not confirm price.");
    }
  };

  const handleModerate = async (obsId, statusVal) => {
    try {
      await api.post(`/admin/deals/observations/${obsId}/moderate`, { status: statusVal });
      showToast(`Observation marked ${statusVal}.`);
      loadDeals();
    } catch {
      showError("Could not moderate observation.");
    }
  };

  const handleShareDeal = async (productId, title) => {
    try {
      const res = await api.post(`/products/${productId}/share-link`);
      const url = `${window.location.origin}/s/${res.data.share_slug}`;
      if (navigator.share) {
        try {
          await navigator.share({ title: `${title} — GatherCart Deal`, url });
          return;
        } catch {
          // Fallback to clipboard
        }
      }
      navigator.clipboard?.writeText(url);
      showToast("Shareable deal link copied!");
    } catch {
      showError("Could not create share link.");
    }
  };

  return (
    <div className="space-y-6">
      {/* Header & Trending Searches */}
      <section className="space-y-4 rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700">
              <Flame className="h-3.5 w-3.5" aria-hidden="true" /> Cheapest-Only Deal Feed
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold tracking-tight text-surface-900 sm:text-3xl">
              Explore &amp; Verified Deals
            </h1>
            <p className="mt-1 text-sm text-surface-500">
              Trending searches, popular categories, and verified price drops across checked stores.
            </p>
          </div>
          <Link
            to="/compare"
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-800"
          >
            <Scale className="h-4 w-4" aria-hidden="true" />
            <span>Compare &amp; Submit Price</span>
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-surface-500">Trending:</span>
          {TRENDING_CHIPS.map((chip) => (
            <Link
              key={chip}
              to={`/search?q=${encodeURIComponent(chip)}`}
              className="rounded-full border border-surface-200 bg-surface-50 px-3 py-1 text-xs font-medium text-surface-700 transition-all hover:border-brand-700/40 hover:bg-brand-50 hover:text-brand-700"
            >
              {chip}
            </Link>
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-surface-100 pt-4">
          <div className="flex gap-2">
            <button
              onClick={() => setTab("verified")}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
                tab === "verified"
                  ? "bg-brand-700 text-white shadow-sm"
                  : "border border-surface-200 bg-white text-surface-700 hover:bg-surface-50"
              }`}
            >
              Verified Deals ({deals.length})
            </button>
            <button
              onClick={() => setTab("pending")}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
                tab === "pending"
                  ? "bg-brand-700 text-white shadow-sm"
                  : "border border-surface-200 bg-white text-surface-700 hover:bg-surface-50"
              }`}
            >
              Awaiting Verification ({pending.length})
            </button>
          </div>

          {tab === "verified" && (
            <div className="flex flex-wrap gap-2">
              <label htmlFor="deals-category-filter" className="sr-only">
                Filter deals by category
              </label>
              <select
                id="deals-category-filter"
                value={category}
                onChange={(e) => setCategory(e.target.value)}
                className="input bg-white min-w-[160px]"
              >
                <option value="">All Categories</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.slug}>
                    {c.name}
                  </option>
                ))}
              </select>
              <label htmlFor="deals-platform-filter" className="sr-only">
                Filter deals by platform
              </label>
              <select
                id="deals-platform-filter"
                value={platform}
                onChange={(e) => setPlatform(e.target.value)}
                className="input bg-white min-w-[160px]"
              >
                {PLATFORMS.map((pl) => (
                  <option key={pl} value={pl === "All" ? "" : pl}>
                    {pl === "All" ? "All Platforms" : pl}
                  </option>
                ))}
              </select>
            </div>
          )}
        </div>
      </section>

      {/* Popular Categories */}
      <section className="space-y-3">
        <h2 className="font-display text-lg font-bold text-surface-900">Popular categories</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4">
          {POPULAR_CATEGORIES.map(({ label, sub, slug, icon: Icon }) => {
            const active = category === slug;
            return (
              <button
                key={label}
                type="button"
                onClick={() => {
                  setTab("verified");
                  setCategory(active ? "" : slug);
                }}
                className={`flex items-center gap-3 rounded-2xl border p-4 text-left transition-all duration-200 ${
                  active
                    ? "border-brand-700 bg-brand-50 shadow-sm"
                    : "border-surface-200 bg-white hover:border-brand-700/50 hover:shadow-md"
                }`}
              >
                <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-brand-700">
                  <Icon className="h-5 w-5" aria-hidden="true" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-surface-900">{label}</p>
                  <p className="truncate text-xs text-surface-500">{sub}</p>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-lg font-bold text-surface-900">
          {tab === "verified" ? "Verified deals & recently updated" : "Community price submissions awaiting verification"}
        </h2>
        <span className="text-xs text-surface-500">Only confirmed live prices shown as verified deals</span>
      </div>

      {loading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <DealSkeleton key={n} />
          ))}
        </div>
      ) : tab === "verified" ? (
        deals.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center">
            <Sparkles className="mx-auto h-9 w-9 text-brand-700/60" aria-hidden="true" />
            <h2 className="mt-2 font-display text-lg font-bold text-surface-900">
              No qualified cheapest deals yet
            </h2>
            <p className="mx-auto mt-1 max-w-md text-sm text-surface-500">
              A product enters this feed only after at least two comparable store listings are verified and one is strictly cheaper. Check "Awaiting Verification" or submit store prices on Compare!
            </p>
            <Link
              to="/compare"
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800"
            >
              Compare Stores
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {deals.map((deal) => (
              <article
                key={deal.id}
                className="flex h-full flex-col justify-between overflow-hidden rounded-2xl border border-surface-200 bg-white p-4 shadow-sm transition-all hover:-translate-y-0.5 hover:border-brand-700/40 hover:shadow-md"
              >
                <div>
                  <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-surface-100">
                    {deal.product.image_url ? (
                      <img
                        src={deal.product.image_url}
                        alt={deal.product.title}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center bg-surface-50 text-xs font-medium text-surface-400">
                        {deal.platform}
                      </div>
                    )}
                    <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-brand-50 px-2.5 py-0.5 text-[11px] font-bold text-brand-700 shadow-sm">
                      <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" /> Save {Number(deal.savings_percentage).toFixed(0)}%
                    </span>
                    <span className="absolute right-2.5 top-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-semibold text-surface-800 shadow-sm">
                      {deal.platform}
                    </span>
                  </div>

                  <Link
                    to={`/products/${deal.product_id}/compare`}
                    className="mt-3 block font-display text-sm font-bold text-surface-900 line-clamp-2 transition-colors hover:text-brand-700"
                  >
                    {deal.product.title}
                  </Link>
                  <p className="mt-1 flex items-center gap-1 text-xs text-surface-500">
                    <Clock className="h-3 w-3 shrink-0" aria-hidden="true" />
                    <span className="truncate">
                      Updated {new Date(deal.verified_at).toLocaleDateString()} · {deal.platform}
                    </span>
                  </p>
                </div>

                <div className="mt-3 border-t border-surface-100 pt-3">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-lg font-extrabold tabular-nums text-surface-900">
                      {formatPrice(deal.effective_price)}
                    </span>
                    <span className="text-xs tabular-nums text-surface-500">
                      Other {formatPrice(deal.competitor_price)}
                    </span>
                  </div>

                  <div className="mt-3 flex items-center gap-2">
                    <Link
                      to={`/products/${deal.product_id}/compare`}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-brand-700 py-2 text-xs font-semibold text-white transition-colors hover:bg-brand-800"
                    >
                      <Scale className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>View Deal</span>
                    </Link>
                    <a
                      href={deal.cheapest_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-xl border border-surface-200 p-2 text-surface-700 transition-colors hover:bg-surface-50"
                      title={`Open on ${deal.platform}`}
                    >
                      <ExternalLink className="h-4 w-4" aria-hidden="true" />
                    </a>
                    <button
                      onClick={() => handleShareDeal(deal.product_id, deal.product.title)}
                      className="rounded-xl border border-surface-200 p-2 text-surface-700 transition-colors hover:bg-surface-50"
                      title="Share deal"
                      aria-label="Share deal"
                    >
                      <Share2 className="h-4 w-4" aria-hidden="true" />
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )
      ) : pending.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center text-sm text-surface-500">
          No community price submissions awaiting verification right now.
        </div>
      ) : (
        <div className="space-y-3">
          {pending.map((obs) => (
            <div
              key={obs.id}
              className="flex flex-col justify-between gap-3 rounded-2xl border border-surface-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-warning-50 px-2.5 py-0.5 text-[11px] font-semibold text-warning-800">
                    Pending verification ({obs.confirmations_count}/2)
                  </span>
                  <span className="text-xs font-semibold text-surface-700">{obs.platform}</span>
                  {obs.location && <span className="text-xs text-surface-500">· {obs.location}</span>}
                </div>
                <Link
                  to={`/products/${obs.product_id}/compare`}
                  className="mt-1 block font-display text-base font-bold text-surface-900 hover:text-brand-700 transition-colors"
                >
                  {obs.product_title}
                </Link>
                <p className="mt-0.5 text-sm font-bold text-brand-700">
                  {formatPrice(obs.effective_price, obs.currency)}{" "}
                  <span className="text-xs font-normal text-surface-500">
                    (Observed {new Date(obs.observed_at).toLocaleString()})
                  </span>
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => handleConfirm(obs.id)}
                  className="inline-flex items-center gap-1 rounded-xl border border-brand-700 px-3 py-1.5 text-xs font-semibold text-brand-700 transition-colors hover:bg-brand-50"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" aria-hidden="true" />
                  <span>Confirm Price</span>
                </button>
                {isMod && (
                  <>
                    <button
                      onClick={() => handleModerate(obs.id, "verified")}
                      className="inline-flex items-center gap-1 rounded-xl bg-brand-700 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-brand-800"
                    >
                      <ShieldCheck className="h-3.5 w-3.5" aria-hidden="true" />
                      <span>Verify</span>
                    </button>
                    <button
                      onClick={() => handleModerate(obs.id, "rejected")}
                      className="rounded-xl bg-danger-600 px-3 py-1.5 text-xs font-semibold text-white transition-colors hover:bg-danger-700"
                    >
                      Reject
                    </button>
                  </>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}