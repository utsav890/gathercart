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

export default function HotDealsPage() {
  const { user } = useAuth();
  const [tab, setTab] = useState("verified"); // verified | pending
  const [deals, setDeals] = useState([]);
  const [pending, setPending] = useState([]);
  const [categories, setCategories] = useState([]);
  const [category, setCategory] = useState("");
  const [platform, setPlatform] = useState("");
  const [loading, setLoading] = useState(true);
  const [toast, setToast] = useState("");

  const isMod = user && ["admin", "moderator"].includes(user.role);

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2800);
  };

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
    if (!user) return showToast("Sign in to confirm community prices.");
    try {
      const res = await api.post(`/deals/observations/${obsId}/confirm`, {});
      showToast(`Confirmed (${res.data.confirmations_count}/2 confirmations)`);
      loadDeals();
    } catch (err) {
      showToast(err.response?.data?.detail || "Could not confirm price.");
    }
  };

  const handleModerate = async (obsId, statusVal) => {
    await api.post(`/admin/deals/observations/${obsId}/moderate`, { status: statusVal });
    showToast(`Observation marked ${statusVal}.`);
    loadDeals();
  };

  const handleShareDeal = async (productId, title) => {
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
  };

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-4 top-20 z-50 rounded-xl bg-[#075B46] px-4 py-2.5 text-sm font-medium text-white shadow-lg">
          {toast}
        </div>
      )}

      {/* Header & Trending Searches */}
      <section className="space-y-4 rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E8EFE9] px-3 py-1 text-xs font-semibold text-[#075B46]">
              <Flame className="h-3.5 w-3.5" /> Cheapest-Only Deal Feed
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold tracking-tight text-[#252821] sm:text-3xl">
              Explore &amp; Verified Deals
            </h1>
            <p className="mt-1 text-sm text-stone-500">
              Trending searches, popular categories, and verified price drops across checked stores.
            </p>
          </div>
          <Link
            to="/compare"
            className="inline-flex shrink-0 items-center gap-2 rounded-xl bg-[#075B46] px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition hover:bg-[#064837]"
          >
            <Scale className="h-4 w-4" />
            <span>Compare &amp; Submit Price</span>
          </Link>
        </div>

        <div className="flex flex-wrap items-center gap-2">
          <span className="text-xs font-medium text-stone-500">Trending:</span>
          {TRENDING_CHIPS.map((chip) => (
            <Link
              key={chip}
              to={`/search?q=${encodeURIComponent(chip)}`}
              className="rounded-full border border-stone-200 bg-[#FAF8F5] px-3 py-1 text-xs font-medium text-stone-700 transition hover:border-[#075B46]/40 hover:bg-[#E8EFE9] hover:text-[#075B46]"
            >
              {chip}
            </Link>
          ))}
        </div>

        <div className="flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-4">
          <div className="flex gap-2">
            <button
              onClick={() => setTab("verified")}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                tab === "verified"
                  ? "bg-[#075B46] text-white"
                  : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
              }`}
            >
              Verified Deals ({deals.length})
            </button>
            <button
              onClick={() => setTab("pending")}
              className={`rounded-full px-4 py-1.5 text-xs font-semibold transition ${
                tab === "pending"
                  ? "bg-[#075B46] text-white"
                  : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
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
                className="rounded-xl border border-stone-200 bg-white px-3 py-1.5 text-xs text-stone-700"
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
                className="rounded-xl border border-stone-200 bg-white px-3 py-1.5 text-xs text-stone-700"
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
        <h2 className="font-display text-lg font-bold text-[#252821]">Popular categories</h2>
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
                className={`flex items-center gap-3 rounded-2xl border p-4 text-left transition ${
                  active
                    ? "border-[#075B46] bg-[#E8EFE9]/60 shadow-sm"
                    : "border-stone-200 bg-white hover:border-[#075B46]/50"
                }`}
              >
                <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-xl bg-[#E8EFE9] text-[#075B46]">
                  <Icon className="h-5 w-5" />
                </span>
                <div className="min-w-0">
                  <p className="truncate text-sm font-semibold text-[#252821]">{label}</p>
                  <p className="truncate text-xs text-stone-500">{sub}</p>
                </div>
              </button>
            );
          })}
        </div>
      </section>

      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <h2 className="font-display text-lg font-bold text-[#252821]">
          {tab === "verified" ? "Verified deals & recently updated" : "Community price submissions awaiting verification"}
        </h2>
        <span className="text-xs text-stone-500">Only confirmed live prices shown as verified deals</span>
      </div>

      {loading ? (
        <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <div key={n} className="h-72 animate-pulse rounded-2xl bg-stone-200/70" />
          ))}
        </div>
      ) : tab === "verified" ? (
        deals.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center">
            <Sparkles className="mx-auto h-9 w-9 text-[#075B46]/60" />
            <h2 className="mt-2 font-display text-lg font-bold text-[#252821]">
              No qualified cheapest deals yet
            </h2>
            <p className="mx-auto mt-1 max-w-md text-sm text-stone-500">
              A product enters this feed only after at least two comparable store listings are verified and one is strictly cheaper. Check "Awaiting Verification" or submit store prices on Compare!
            </p>
            <Link
              to="/compare"
              className="mt-4 inline-flex items-center gap-2 rounded-xl bg-[#075B46] px-4 py-2 text-sm font-semibold text-white hover:bg-[#064837]"
            >
              Compare Stores
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-4">
            {deals.map((deal) => (
              <article
                key={deal.id}
                className="flex h-full flex-col justify-between overflow-hidden rounded-2xl border border-stone-200 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-[#075B46]/40 hover:shadow-md"
              >
                <div>
                  <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-stone-100">
                    {deal.product.image_url ? (
                      <img
                        src={deal.product.image_url}
                        alt={deal.product.title}
                        className="h-full w-full object-cover"
                      />
                    ) : (
                      <div className="flex h-full items-center justify-center bg-[#F8F6F0] text-xs font-medium text-stone-400">
                        {deal.platform}
                      </div>
                    )}
                    <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-[#E8EFE9] px-2.5 py-0.5 text-[11px] font-bold text-[#075B46] shadow-sm">
                      <BadgeCheck className="h-3.5 w-3.5" /> Save {Number(deal.savings_percentage).toFixed(0)}%
                    </span>
                    <span className="absolute right-2.5 top-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-semibold text-[#252821] shadow-sm">
                      {deal.platform}
                    </span>
                  </div>

                  <Link
                    to={`/products/${deal.product_id}/compare`}
                    className="mt-3 block font-display text-sm font-bold text-[#252821] line-clamp-2 hover:text-[#075B46]"
                  >
                    {deal.product.title}
                  </Link>
                  <p className="mt-1 flex items-center gap-1 text-xs text-stone-500">
                    <Clock className="h-3 w-3 shrink-0" />
                    <span className="truncate">
                      Updated {new Date(deal.verified_at).toLocaleDateString()} · {deal.platform}
                    </span>
                  </p>
                </div>

                <div className="mt-3 border-t border-stone-100 pt-3">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-lg font-extrabold tabular-nums text-[#252821]">
                      {formatPrice(deal.effective_price)}
                    </span>
                    <span className="text-xs tabular-nums text-stone-500">
                      Other {formatPrice(deal.competitor_price)}
                    </span>
                  </div>

                  <div className="mt-3 flex items-center gap-2">
                    <Link
                      to={`/products/${deal.product_id}/compare`}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#075B46] py-2 text-xs font-semibold text-white transition hover:bg-[#064837]"
                    >
                      <Scale className="h-3.5 w-3.5" />
                      <span>View Deal</span>
                    </Link>
                    <a
                      href={deal.cheapest_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-xl border border-stone-200 p-2 text-stone-700 transition hover:bg-stone-50"
                      title={`Open on ${deal.platform}`}
                    >
                      <ExternalLink className="h-4 w-4" />
                    </a>
                    <button
                      onClick={() => handleShareDeal(deal.product_id, deal.product.title)}
                      className="rounded-xl border border-stone-200 p-2 text-stone-700 transition hover:bg-stone-50"
                      title="Share deal"
                    >
                      <Share2 className="h-4 w-4" />
                    </button>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )
      ) : pending.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-stone-500">
          No community price submissions awaiting verification right now.
        </div>
      ) : (
        <div className="space-y-3">
          {pending.map((obs) => (
            <div
              key={obs.id}
              className="flex flex-col justify-between gap-3 rounded-2xl border border-stone-200 bg-white p-4 shadow-sm sm:flex-row sm:items-center"
            >
              <div>
                <div className="flex flex-wrap items-center gap-2">
                  <span className="rounded-full bg-amber-50 px-2.5 py-0.5 text-[11px] font-semibold text-amber-800">
                    Pending verification ({obs.confirmations_count}/2)
                  </span>
                  <span className="text-xs font-semibold text-stone-700">{obs.platform}</span>
                  {obs.location && <span className="text-xs text-stone-500">· {obs.location}</span>}
                </div>
                <Link
                  to={`/products/${obs.product_id}/compare`}
                  className="mt-1 block font-display text-base font-bold text-[#252821] hover:text-[#075B46]"
                >
                  {obs.product_title}
                </Link>
                <p className="mt-0.5 text-sm font-bold text-[#075B46]">
                  {formatPrice(obs.effective_price, obs.currency)}{" "}
                  <span className="text-xs font-normal text-stone-500">
                    (Observed {new Date(obs.observed_at).toLocaleString()})
                  </span>
                </p>
              </div>

              <div className="flex flex-wrap items-center gap-2">
                <button
                  onClick={() => handleConfirm(obs.id)}
                  className="inline-flex items-center gap-1 rounded-xl border border-[#075B46] px-3 py-1.5 text-xs font-semibold text-[#075B46] hover:bg-[#E8EFE9]"
                >
                  <CheckCircle2 className="h-3.5 w-3.5" />
                  <span>Confirm Price</span>
                </button>
                {isMod && (
                  <>
                    <button
                      onClick={() => handleModerate(obs.id, "verified")}
                      className="inline-flex items-center gap-1 rounded-xl bg-[#075B46] px-3 py-1.5 text-xs font-semibold text-white hover:bg-[#064837]"
                    >
                      <ShieldCheck className="h-3.5 w-3.5" />
                      <span>Verify</span>
                    </button>
                    <button
                      onClick={() => handleModerate(obs.id, "rejected")}
                      className="rounded-xl bg-rose-600 px-3 py-1.5 text-xs font-semibold text-white hover:bg-rose-700"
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
