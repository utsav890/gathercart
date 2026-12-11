import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  BadgeCheck,
  CheckCircle2,
  Clock,
  ExternalLink,
  Flame,
  Scale,
  Share2,
  ShieldCheck,
  Sparkles,
} from "lucide-react";
import api from "../api/client";
import { formatPrice } from "../components/ProductCard";
import { useAuth } from "../context/AuthContext";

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

      {/* Header */}
      <section className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-center">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#E8EFE9] px-3 py-1 text-xs font-semibold text-[#075B46]">
              <Flame className="h-3.5 w-3.5" /> Cheapest-Only Deal Feed
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold text-[#252821]">
              Verified Cheapest Deals
            </h1>
            <p className="mt-1 text-sm text-stone-500">
              Only products with verified, fresh listings that are genuinely cheaper than at least one comparable checked store appear here.
            </p>
          </div>
          <Link
            to="/compare"
            className="inline-flex shrink-0 items-center gap-2 rounded-2xl bg-[#075B46] px-4 py-2.5 text-sm font-semibold text-white hover:bg-[#064837]"
          >
            <Scale className="h-4 w-4" />
            <span>Compare & Submit Price</span>
          </Link>
        </div>

        <div className="mt-5 flex flex-wrap items-center justify-between gap-3 border-t border-stone-100 pt-4">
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
              <select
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
              <select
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
          <div className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
            {deals.map((deal) => (
              <article
                key={deal.id}
                className="flex flex-col overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-sm transition hover:-translate-y-0.5 hover:shadow-md"
              >
                <div className="relative aspect-[4/3] bg-stone-100">
                  {deal.product.image_url ? (
                    <img
                      src={deal.product.image_url}
                      alt={deal.product.title}
                      className="h-full w-full object-cover"
                    />
                  ) : (
                    <div className="flex h-full items-center justify-center bg-[#F8F6F0] text-xs text-stone-400">
                      {deal.platform}
                    </div>
                  )}
                  <span className="absolute left-3 top-3 inline-flex items-center gap-1 rounded-full bg-[#075B46] px-2.5 py-1 text-xs font-bold text-white shadow-sm">
                    Save {Number(deal.savings_percentage).toFixed(0)}%
                  </span>
                  <span className="absolute right-3 top-3 rounded-full bg-white/95 px-2.5 py-1 text-[11px] font-semibold text-[#252821] shadow-sm">
                    {deal.platform}
                  </span>
                </div>

                <div className="flex flex-1 flex-col p-4">
                  <Link
                    to={`/products/${deal.product_id}/compare`}
                    className="font-display text-base font-bold text-[#252821] line-clamp-2 hover:text-[#075B46]"
                  >
                    {deal.product.title}
                  </Link>
                  {deal.product.brand && (
                    <p className="mt-0.5 text-xs text-stone-500">{deal.product.brand}</p>
                  )}

                  <div className="mt-3 rounded-xl border border-[#075B46]/15 bg-[#E8EFE9]/60 p-3">
                    <div className="flex items-baseline justify-between">
                      <span className="text-xl font-bold text-[#075B46]">
                        {formatPrice(deal.effective_price)}
                      </span>
                      <span className="text-xs text-stone-500 line-through">
                        {formatPrice(deal.competitor_price)}
                      </span>
                    </div>
                    <p className="mt-1 flex items-center gap-1 text-[11px] font-semibold text-[#075B46]">
                      <BadgeCheck className="h-3.5 w-3.5" />
                      <span>
                        Save {formatPrice(deal.savings_amount)} · Cheapest among {deal.comparison_count} checked listings
                      </span>
                    </p>
                    <p className="mt-0.5 flex items-center gap-1 text-[10px] text-stone-500">
                      <Clock className="h-3 w-3" />
                      <span>Verified {new Date(deal.verified_at).toLocaleString()}</span>
                    </p>
                  </div>

                  <div className="mt-auto flex items-center gap-2 pt-4">
                    <Link
                      to={`/products/${deal.product_id}/compare`}
                      className="flex flex-1 items-center justify-center gap-1.5 rounded-xl bg-[#075B46] py-2 text-xs font-semibold text-white hover:bg-[#064837]"
                    >
                      <Scale className="h-3.5 w-3.5" />
                      <span>View Deal</span>
                    </Link>
                    <a
                      href={deal.cheapest_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="rounded-xl border border-stone-200 p-2 text-stone-700 hover:bg-stone-50"
                      title={`Open on ${deal.platform}`}
                    >
                      <ExternalLink className="h-4 w-4" />
                    </a>
                    <button
                      onClick={() => handleShareDeal(deal.product_id, deal.product.title)}
                      className="rounded-xl border border-stone-200 p-2 text-stone-700 hover:bg-stone-50"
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
