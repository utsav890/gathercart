import { useCallback, useEffect, useMemo, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Award,
  BadgeCheck,
  Bookmark,
  Clock,
  ExternalLink,
  Flag,
  Heart,
  Link2,
  MapPin,
  MessageCircle,
  PlusCircle,
  Scale,
  Search,
  Send,
  ShoppingBag,
  Sparkles,
  X,
} from "lucide-react";
import api from "../api/client";
import { formatPrice } from "../components/ProductCard";
import ReportModal from "../components/ReportModal";
import SafeLinkModal from "../components/SafeLinkModal";
import SafeProductImage from "../components/SafeProductImage";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";
import { useUserLocation } from "../hooks/useUserLocation";

const PLATFORMS = ["All", "Amazon", "Flipkart", "Zepto", "Blinkit", "Myntra", "Nykaa", "Other"];
const SEARCH_SUGGESTIONS = [
  "Amul Taaza milk 1 litre",
  "Wireless mouse under ₹1,000",
  "Cheapest 5-star AC under ₹35,000",
  "Compare Maggi 70g prices",
];
const RECENT_SEARCHES_KEY = "gathercart_recent_searches";

export default function HomeFeedPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const { location: userLocation, detecting: detectingLocation, detectLocation } = useUserLocation();
  const [searchInput, setSearchInput] = useState("");
  const [searchFocused, setSearchFocused] = useState(false);
  const [recentSearches, setRecentSearches] = useState(() => {
    try {
      const saved = localStorage.getItem(RECENT_SEARCHES_KEY);
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });
  const [verifiedDeals, setVerifiedDeals] = useState([]);
  const [pendingDeals, setPendingDeals] = useState([]);
  const [dealsLoading, setDealsLoading] = useState(true);
  const [communityTab, setCommunityTab] = useState("community"); // community | pending
  const [posts, setPosts] = useState([]);
  const [categories, setCategories] = useState([]);
  const [filterBy, setFilterBy] = useState("recent");
  const [selectedCategory, setSelectedCategory] = useState("");
  const [selectedPlatform, setSelectedPlatform] = useState("");
  const [loading, setLoading] = useState(true);
  const [openComments, setOpenComments] = useState({});
  const [commentInputs, setCommentInputs] = useState({});
  const [reportTarget, setReportTarget] = useState(null);
  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2500);
  };

  useEffect(() => {
    api.get("/products/categories").then((res) => setCategories(res.data)).catch(() => {});
    Promise.all([api.get("/deals"), api.get("/deals/pending")])
      .then(([dealsRes, pendingRes]) => {
        setVerifiedDeals(Array.isArray(dealsRes.data) ? dealsRes.data : []);
        setPendingDeals(Array.isArray(pendingRes.data) ? pendingRes.data : []);
      })
      .catch(() => {
        setVerifiedDeals([]);
        setPendingDeals([]);
      })
      .finally(() => setDealsLoading(false));
  }, []);

  const autocompleteItems = useMemo(() => {
    const q = searchInput.trim().toLowerCase();
    if (!q || /^https?:\/\//i.test(q)) return [];
    const pool = [
      ...SEARCH_SUGGESTIONS,
      ...recentSearches,
      ...verifiedDeals.map((d) => d.product?.title).filter(Boolean),
    ];
    const unique = Array.from(new Set(pool));
    return unique.filter((item) => item.toLowerCase().includes(q)).slice(0, 5);
  }, [searchInput, recentSearches, verifiedDeals]);

  const submitSearchQuery = (rawQuery) => {
    const q = (rawQuery || "").trim();
    if (!q) return;
    const nextRecent = [q, ...recentSearches.filter((item) => item !== q)].slice(0, 5);
    setRecentSearches(nextRecent);
    try {
      localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(nextRecent));
    } catch {
      // ignore storage errors
    }
    setSearchFocused(false);
    navigate(`/search?q=${encodeURIComponent(q)}`);
  };

  const loadFeed = useCallback(async () => {
    setLoading(true);
    try {
      const params = { filter_by: filterBy };
      if (selectedCategory) params.category = selectedCategory;
      if (selectedPlatform && selectedPlatform !== "All") params.platform = selectedPlatform;
      const res = await api.get("/feed", { params });
      setPosts(res.data);
    } catch {
      setPosts([]);
    } finally {
      setLoading(false);
    }
  }, [filterBy, selectedCategory, selectedPlatform]);

  useEffect(() => {
    loadFeed();
  }, [loadFeed]);

  const handleLike = async (postId) => {
    if (!user) return showToast("Sign in to like finds.");
    const res = await api.post(`/posts/${postId}/like`);
    setPosts((prev) =>
      prev.map((p) =>
        p.id === postId
          ? { ...p, is_liked: res.data.liked, likes_count: res.data.likes_count }
          : p
      )
    );
  };

  const handleSaveProduct = async (productId) => {
    if (!user) return showToast("Sign in to save products.");
    const res = await api.post(`/products/${productId}/save`);
    setPosts((prev) =>
      prev.map((p) =>
        p.product.id === productId
          ? {
              ...p,
              product: {
                ...p.product,
                is_saved: res.data.saved,
                saves_count: res.data.saves_count,
              },
            }
          : p
      )
    );
  };

  const handleAddToCart = async (productId) => {
    if (!user) return showToast("Sign in to add items to your Organizer Cart.");
    await api.post("/cart/items", { product_id: productId, quantity: 1 });
    showToast("Added to your Organizer Cart!");
  };

  const toggleComments = async (postId) => {
    if (openComments[postId]) {
      setOpenComments((prev) => ({ ...prev, [postId]: null }));
      return;
    }
    const res = await api.get(`/posts/${postId}/comments`);
    setOpenComments((prev) => ({ ...prev, [postId]: res.data }));
  };

  const submitComment = async (e, postId) => {
    e.preventDefault();
    if (!user) return showToast("Sign in to comment.");
    const text = (commentInputs[postId] || "").trim();
    if (!text) return;
    await api.post(`/posts/${postId}/comments`, { content: text });
    setCommentInputs((prev) => ({ ...prev, [postId]: "" }));
    const res = await api.get(`/posts/${postId}/comments`);
    setOpenComments((prev) => ({ ...prev, [postId]: res.data }));
    setPosts((prev) =>
      prev.map((p) => (p.id === postId ? { ...p, comments_count: p.comments_count + 1 } : p))
    );
  };

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-4 top-20 z-50 rounded-xl bg-emerald-900 px-4 py-2.5 text-sm font-medium text-white shadow-lg">
          {toast}
        </div>
      )}

      {/* AI-Powered Smart Product Search Hero */}
      <section className="rounded-3xl border border-emerald-900/15 bg-gradient-to-br from-white via-[#FAF8F5] to-[#E8EFE9]/55 p-6 shadow-sm sm:p-8">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-[#075B46] px-3 py-1 text-xs font-semibold text-white">
              <Sparkles className="h-3.5 w-3.5 text-[#D6B878]" /> AI Product Discovery &amp; Price Comparison
            </span>
            <h1 className="mt-3 font-display text-2xl font-bold tracking-tight text-stone-900 sm:text-4xl">
              Find the lowest verified price across stores with AI
            </h1>
            <p className="mt-1.5 max-w-2xl text-sm text-stone-600 sm:text-base">
              Compare prices across multiple shopping platforms with AI, or browse community-shared finds below.
            </p>
          </div>
          <Link
            to="/share"
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-2xl border border-[#075B46]/25 bg-white px-4 py-2.5 text-sm font-semibold text-[#075B46] shadow-sm transition hover:bg-[#E8EFE9]/60"
          >
            <PlusCircle className="h-4 w-4" />
            <span>Share a Find</span>
          </Link>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            submitSearchQuery(searchInput);
          }}
          className="relative mt-6"
        >
          <div className="flex flex-col gap-2.5 sm:flex-row">
            <div className="relative flex-1">
              {/^https?:\/\//i.test(searchInput.trim()) ? (
                <Link2 className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-emerald-700" />
              ) : (
                <Search className="pointer-events-none absolute left-4 top-1/2 h-5 w-5 -translate-y-1/2 text-stone-400" />
              )}
              <input
                type="text"
                name="search"
                value={searchInput}
                onFocus={() => setSearchFocused(true)}
                onBlur={() => setTimeout(() => setSearchFocused(false), 150)}
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search any product or paste a shopping link..."
                aria-label="Search any product or paste a shopping link"
                autoComplete="off"
                className="w-full rounded-2xl border border-stone-200 bg-white py-4 pl-12 pr-24 text-sm text-stone-900 shadow-sm outline-none transition placeholder:text-stone-400 focus:border-[#075B46] focus:ring-2 focus:ring-[#075B46]/15 sm:text-base"
              />
              <div className="absolute right-3 top-1/2 flex -translate-y-1/2 items-center gap-1.5">
                {/^https?:\/\//i.test(searchInput.trim()) && (
                  <span className="rounded-full bg-emerald-50 px-2 py-0.5 text-[11px] font-semibold text-emerald-800">
                    URL
                  </span>
                )}
                {searchInput && (
                  <button
                    type="button"
                    onClick={() => setSearchInput("")}
                    aria-label="Clear search"
                    className="rounded-full p-1 text-stone-400 transition hover:bg-stone-100 hover:text-stone-700"
                  >
                    <X className="h-4 w-4" />
                  </button>
                )}
              </div>

              {/* Autocomplete Dropdown */}
              {searchFocused && autocompleteItems.length > 0 && (
                <ul className="absolute left-0 right-0 top-full z-20 mt-1.5 overflow-hidden rounded-2xl border border-stone-200 bg-white shadow-lg">
                  {autocompleteItems.map((item) => (
                    <li key={item}>
                      <button
                        type="button"
                        onMouseDown={() => submitSearchQuery(item)}
                        className="flex w-full items-center gap-2.5 px-4 py-2.5 text-left text-sm text-stone-700 transition hover:bg-[#E8EFE9]/60 hover:text-[#075B46]"
                      >
                        <Search className="h-3.5 w-3.5 shrink-0 text-stone-400" />
                        <span className="truncate">{item}</span>
                      </button>
                    </li>
                  ))}
                </ul>
              )}
            </div>
            <button
              type="submit"
              disabled={!searchInput.trim()}
              className="inline-flex items-center justify-center gap-2 rounded-2xl bg-[#075B46] px-7 py-4 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-950 disabled:cursor-not-allowed disabled:opacity-50 sm:text-base"
            >
              <span>Search</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </form>

        <div className="mt-4 flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-[#E8EFE9] px-2.5 py-1 text-xs font-medium text-[#075B46]">
            <MapPin className="h-3 w-3" />
            {userLocation.label ? (
              <span>{userLocation.label}</span>
            ) : detectingLocation ? (
              <span>Detecting location...</span>
            ) : (
              <button
                type="button"
                onClick={() => detectLocation()}
                className="underline hover:text-emerald-950"
              >
                Detect location
              </button>
            )}
          </span>
          <span className="text-xs font-medium text-stone-500">Popular:</span>
          {SEARCH_SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => submitSearchQuery(suggestion)}
              className="rounded-full border border-stone-200 bg-white px-3 py-1 text-xs font-medium text-stone-700 transition hover:border-[#075B46]/40 hover:bg-[#E8EFE9]/60 hover:text-[#075B46]"
            >
              {suggestion}
            </button>
          ))}
          {recentSearches.length > 0 && (
            <>
              <span className="ml-1 inline-flex items-center gap-1 text-xs font-medium text-stone-400">
                <Clock className="h-3 w-3" /> Recent:
              </span>
              {recentSearches.slice(0, 3).map((item) => (
                <button
                  key={item}
                  type="button"
                  onClick={() => submitSearchQuery(item)}
                  className="rounded-full bg-stone-100 px-2.5 py-1 text-xs text-stone-600 transition hover:bg-stone-200"
                >
                  {item.length > 32 ? `${item.slice(0, 32)}...` : item}
                </button>
              ))}
            </>
          )}
        </div>
      </section>

      {/* Dedicated Verified Price Discovery Section */}
      <section className="space-y-4">
        <div className="flex flex-wrap items-end justify-between gap-2">
          <div>
            <span className="inline-flex items-center gap-1 text-xs font-bold uppercase tracking-wider text-[#075B46]">
              <Award className="h-3.5 w-3.5" /> Independently Verified
            </span>
            <h2 className="mt-0.5 font-display text-xl font-bold text-stone-900 sm:text-2xl">
              Lowest Verified Prices
            </h2>
          </div>
          <Link
            to="/deals"
            className="inline-flex items-center gap-1 text-xs font-semibold text-[#075B46] hover:underline"
          >
            <span>Explore all verified deals</span>
            <ArrowRight className="h-3.5 w-3.5" />
          </Link>
        </div>

        {dealsLoading ? (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {[1, 2, 3, 4].map((n) => (
              <div key={n} className="h-72 animate-pulse rounded-2xl bg-stone-200/70" />
            ))}
          </div>
        ) : verifiedDeals.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-6 text-center text-sm text-stone-600">
            <p className="font-semibold text-stone-900">No multi-store verified deals qualified yet.</p>
            <p className="mt-1 text-xs text-stone-500">
              Products appear here only when at least two comparable store listings are independently verified and one is strictly cheaper.
            </p>
            <Link
              to="/compare"
              className="mt-3 inline-flex items-center gap-1.5 rounded-xl bg-[#075B46] px-4 py-2 text-xs font-semibold text-white hover:bg-emerald-950"
            >
              <Scale className="h-3.5 w-3.5" /> Compare Store Prices
            </Link>
          </div>
        ) : (
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
            {verifiedDeals.slice(0, 8).map((deal) => (
              <article
                key={deal.id}
                className="flex h-full flex-col justify-between overflow-hidden rounded-2xl border border-stone-200 bg-white p-4 shadow-sm transition hover:-translate-y-0.5 hover:border-[#075B46]/40 hover:shadow-md"
              >
                <div>
                  <div className="relative aspect-[4/3] overflow-hidden rounded-xl bg-[#FAF8F5]">
                    <SafeProductImage
                      src={deal.product?.image_url}
                      alt={deal.product?.title}
                      fallbackLabel={deal.platform}
                    />
                    <span className="absolute left-2.5 top-2.5 inline-flex items-center gap-1 rounded-full bg-[#E8EFE9] px-2.5 py-0.5 text-[11px] font-bold text-[#075B46] shadow-sm">
                      <BadgeCheck className="h-3.5 w-3.5" /> Save {Number(deal.savings_percentage).toFixed(0)}%
                    </span>
                    <span className="absolute right-2.5 top-2.5 rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-semibold text-stone-800 shadow-sm">
                      {deal.platform}
                    </span>
                  </div>

                  <Link
                    to={`/products/${deal.product_id}/compare`}
                    className="mt-3 block font-display text-sm font-bold text-stone-900 line-clamp-2 hover:text-[#075B46]"
                  >
                    {deal.product?.title}
                  </Link>
                  <p className="mt-0.5 text-xs text-stone-500">
                    {[deal.product?.brand, deal.product?.pack_size].filter(Boolean).join(" · ") || "Verified product"}
                  </p>
                </div>

                <div className="mt-3 border-t border-stone-100 pt-3">
                  <div className="flex items-baseline justify-between gap-2">
                    <span className="text-lg font-extrabold tabular-nums text-[#075B46]">
                      {formatPrice(deal.effective_price)}
                    </span>
                    <span className="text-xs font-medium text-emerald-700 tabular-nums">
                      Save {formatPrice(deal.savings_amount)}
                    </span>
                  </div>
                  <p className="mt-0.5 flex items-center gap-1 text-[11px] text-stone-500">
                    <Clock className="h-3 w-3 shrink-0" />
                    <span>Verified {new Date(deal.verified_at).toLocaleDateString()}</span>
                  </p>
                  <div className="mt-3 flex items-center gap-2">
                    <a
                      href={deal.cheapest_url}
                      target="_blank"
                      rel="noopener noreferrer"
                      className="flex flex-1 items-center justify-center gap-1 rounded-xl bg-[#075B46] py-2 text-xs font-semibold text-white transition hover:bg-emerald-950"
                    >
                      <span>View Product</span>
                      <ExternalLink className="h-3.5 w-3.5" />
                    </a>
                    <Link
                      to={`/products/${deal.product_id}/compare`}
                      className="inline-flex items-center justify-center gap-1 rounded-xl border border-stone-200 px-3 py-2 text-xs font-semibold text-stone-700 transition hover:bg-stone-50"
                      title="Compare stores"
                    >
                      <Scale className="h-3.5 w-3.5" />
                    </Link>
                  </div>
                </div>
              </article>
            ))}
          </div>
        )}
      </section>

      {/* Community Shopping Feed Section Header */}
      <section className="space-y-3 border-t border-stone-200/80 pt-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h2 className="font-display text-xl font-bold text-stone-900">
              Community-Reported Finds &amp; Pending Submissions
            </h2>
            <p className="text-xs text-stone-500">
              Prices shared by community members are labeled separately from independently verified deals.
            </p>
          </div>
          <div className="flex gap-2">
            <button
              type="button"
              onClick={() => setCommunityTab("community")}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                communityTab === "community"
                  ? "bg-[#075B46] text-white"
                  : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
              }`}
            >
              Community Finds ({posts.length})
            </button>
            <button
              type="button"
              onClick={() => setCommunityTab("pending")}
              className={`rounded-full px-3.5 py-1.5 text-xs font-semibold transition ${
                communityTab === "pending"
                  ? "bg-[#075B46] text-white"
                  : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
              }`}
            >
              Pending Verification ({pendingDeals.length})
            </button>
          </div>
        </div>
      </section>

      {/* Filters */}
      <section className="space-y-3">
        <div className="flex flex-wrap items-center gap-2">
          {[
            { id: "recent", label: "Recent" },
            { id: "popular", label: "Popular" },
            { id: "following", label: "Following" },
          ].map((tab) => (
            <button
              key={tab.id}
              onClick={() => setFilterBy(tab.id)}
              className={`rounded-full px-4 py-1.5 text-sm font-medium transition ${
                filterBy === tab.id
                  ? "bg-emerald-800 text-white"
                  : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
              }`}
            >
              {tab.label}
            </button>
          ))}

          <label htmlFor="home-category-filter" className="sr-only">
            Filter by category
          </label>
          <select
            id="home-category-filter"
            value={selectedCategory}
            onChange={(e) => setSelectedCategory(e.target.value)}
            className="rounded-full border border-stone-200 bg-white px-3.5 py-1.5 text-sm text-stone-700 focus:border-emerald-700 focus:outline-none"
          >
            <option value="">All Categories</option>
            {categories.map((c) => (
              <option key={c.id} value={c.slug}>
                {c.name}
              </option>
            ))}
          </select>

          <label htmlFor="home-store-filter" className="sr-only">
            Filter by store
          </label>
          <select
            id="home-store-filter"
            value={selectedPlatform}
            onChange={(e) => setSelectedPlatform(e.target.value)}
            className="rounded-full border border-stone-200 bg-white px-3.5 py-1.5 text-sm text-stone-700 focus:border-emerald-700 focus:outline-none"
          >
            {PLATFORMS.map((pl) => (
              <option key={pl} value={pl === "All" ? "" : pl}>
                {pl === "All" ? "All Stores" : pl}
              </option>
            ))}
          </select>
        </div>
      </section>

      {/* Feed Posts or Pending Verification */}
      {communityTab === "pending" ? (
        pendingDeals.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center text-sm text-stone-500">
            No price submissions awaiting verification right now.
          </div>
        ) : (
          <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {pendingDeals.map((obs) => (
              <div
                key={obs.id}
                className="flex h-full flex-col justify-between rounded-2xl border border-amber-200 bg-amber-50/40 p-4 text-xs"
              >
                <div>
                  <div className="flex items-center justify-between gap-2">
                    <span className="rounded-full bg-white px-2.5 py-0.5 font-semibold text-stone-800">
                      {obs.platform}
                    </span>
                    <span className="rounded-full bg-amber-100 px-2.5 py-0.5 font-semibold text-amber-900">
                      Awaiting verification
                    </span>
                  </div>
                  <p className="mt-2.5 text-lg font-extrabold text-stone-900 tabular-nums">
                    {formatPrice(obs.effective_price, obs.currency)}
                  </p>
                  {obs.location && <p className="mt-0.5 text-stone-500">Area: {obs.location}</p>}
                </div>
                <div className="mt-3 flex items-center justify-between border-t border-amber-200/60 pt-2.5">
                  <span className="text-stone-500">{new Date(obs.observed_at).toLocaleDateString()}</span>
                  <Link
                    to={`/products/${obs.product_id}/compare`}
                    className="font-semibold text-[#075B46] hover:underline"
                  >
                    Compare &amp; Confirm →
                  </Link>
                </div>
              </div>
            ))}
          </div>
        )
      ) : loading ? (
        <div className="grid gap-5 md:grid-cols-2">
          {[1, 2].map((n) => (
            <div key={n} className="h-80 animate-pulse rounded-3xl bg-stone-200/70" />
          ))}
        </div>
      ) : posts.length === 0 ? (
        <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center">
          <p className="font-display text-lg font-bold text-stone-800">
            {filterBy === "following"
              ? "No finds from people you follow yet"
              : "No community finds here yet"}
          </p>
          <p className="mt-1 text-sm text-stone-500">
            Be the first to share a useful product link with your friends!
          </p>
          <Link
            to="/share"
            className="mt-4 inline-flex items-center gap-2 rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
          >
            <PlusCircle className="h-4 w-4" /> Share a Product
          </Link>
        </div>
      ) : (
        <div className="grid gap-6 md:grid-cols-2">
          {posts.map((post) => {
            const prod = post.product;
            const link = prod.primary_link;
            const priceText = formatPrice(
              post.observed_price ?? prod.latest_observed_price,
              post.currency || prod.latest_currency || "INR"
            );

            return (
              <article
                key={post.id}
                className="flex flex-col overflow-hidden rounded-3xl border border-stone-200/90 bg-white shadow-sm"
              >
                {/* Author Header */}
                <div className="flex items-center justify-between px-4 py-3">
                  <Link to={`/u/${post.username}`} className="flex items-center gap-2.5">
                    <div className="flex h-9 w-9 items-center justify-center rounded-full bg-emerald-100 font-display text-sm font-bold text-emerald-900">
                      {post.display_name?.charAt(0)?.toUpperCase() || "U"}
                    </div>
                    <div>
                      <p className="text-sm font-semibold text-stone-900">{post.display_name}</p>
                      <p className="text-xs text-stone-500">
                        @{post.username} · {new Date(post.created_at).toLocaleDateString()}
                      </p>
                    </div>
                  </Link>
                  {link && (
                    <span className="rounded-full bg-stone-100 px-3 py-1 text-xs font-semibold text-stone-700">
                      {link.platform}
                    </span>
                  )}
                </div>

                {/* Product Image */}
                <Link to={`/products/${prod.id}`} className="relative aspect-[4/3] w-full overflow-hidden bg-[#FAF8F5]">
                  <SafeProductImage
                    src={prod.image_url}
                    alt={prod.title}
                    fallbackLabel={link?.platform || link?.domain || "Community Find"}
                  />
                  <span className="absolute left-3 top-3 rounded-full bg-white/95 px-2.5 py-0.5 text-[11px] font-semibold text-stone-700 shadow-sm">
                    Community reported
                  </span>
                </Link>

                {/* Content */}
                <div className="flex flex-1 flex-col p-4">
                  <Link
                    to={`/products/${prod.id}`}
                    className="font-display text-base font-bold text-stone-900 line-clamp-2 hover:text-emerald-800"
                  >
                    {prod.title}
                  </Link>

                  {post.caption && (
                    <p className="mt-1.5 text-sm text-stone-600">{post.caption}</p>
                  )}

                  {priceText && (
                    <div className="mt-2.5 flex flex-wrap items-baseline gap-2">
                      <span className="text-base font-bold text-emerald-800">{priceText}</span>
                      <span className="text-[11px] text-stone-400">
                        Community reported — not independently verified.
                      </span>
                    </div>
                  )}

                  {/* Actions */}
                  <div className="mt-auto pt-4">
                    <div className="flex flex-wrap items-center gap-2 border-t border-stone-100 pt-3">
                      <button
                        onClick={() => handleLike(post.id)}
                        className={`flex items-center gap-1.5 rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                          post.is_liked
                            ? "bg-rose-50 text-rose-600"
                            : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                        }`}
                      >
                        <Heart className={`h-4 w-4 ${post.is_liked ? "fill-rose-600" : ""}`} />
                        <span>{post.likes_count}</span>
                      </button>

                      <button
                        onClick={() => toggleComments(post.id)}
                        className="flex items-center gap-1.5 rounded-xl bg-stone-100 px-3 py-1.5 text-xs font-medium text-stone-700 hover:bg-stone-200"
                      >
                        <MessageCircle className="h-4 w-4" />
                        <span>{post.comments_count}</span>
                      </button>

                      <button
                        onClick={() => handleSaveProduct(prod.id)}
                        className={`flex items-center gap-1 rounded-xl px-3 py-1.5 text-xs font-medium transition ${
                          prod.is_saved
                            ? "bg-emerald-50 text-emerald-800"
                            : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                        }`}
                      >
                        <Bookmark className={`h-4 w-4 ${prod.is_saved ? "fill-emerald-800" : ""}`} />
                        <span>Save</span>
                      </button>

                      <button
                        onClick={() => handleAddToCart(prod.id)}
                        className="ml-auto flex items-center gap-1.5 rounded-xl bg-emerald-800 px-3.5 py-1.5 text-xs font-semibold text-white hover:bg-emerald-900"
                      >
                        <ShoppingBag className="h-3.5 w-3.5" />
                        <span>Add to List</span>
                      </button>

                      {link && (
                        <button
                          onClick={() => openSafeLink(prod.id)}
                          className="rounded-xl border border-stone-200 p-1.5 text-stone-600 hover:bg-stone-50"
                          title={`Open on ${link.domain}`}
                        >
                          <ExternalLink className="h-4 w-4" />
                        </button>
                      )}

                      <button
                        onClick={() => setReportTarget({ type: "post", id: post.id })}
                        className="rounded-xl p-1.5 text-stone-400 hover:bg-stone-100 hover:text-rose-600"
                        title="Report post"
                      >
                        <Flag className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    {/* Comments Drawer */}
                    {openComments[post.id] && (
                      <div className="mt-3 space-y-2.5 rounded-2xl bg-stone-50 p-3">
                        {openComments[post.id].length === 0 ? (
                          <p className="text-xs text-stone-500">No comments yet. Start the conversation!</p>
                        ) : (
                          openComments[post.id].map((c) => (
                            <div key={c.id} className="text-xs">
                              <span className="font-semibold text-stone-900">@{c.username}</span>{" "}
                              <span className="text-stone-700">{c.content}</span>
                            </div>
                          ))
                        )}
                        <form onSubmit={(e) => submitComment(e, post.id)} className="flex gap-2">
                          <input
                            type="text"
                            value={commentInputs[post.id] || ""}
                            onChange={(e) =>
                              setCommentInputs((prev) => ({ ...prev, [post.id]: e.target.value }))
                            }
                            placeholder="Write a comment..."
                            className="flex-1 rounded-xl border border-stone-200 bg-white px-3 py-1.5 text-xs focus:border-emerald-700 focus:outline-none"
                          />
                          <button
                            type="submit"
                            className="rounded-xl bg-emerald-800 px-3 py-1.5 text-white hover:bg-emerald-900"
                          >
                            <Send className="h-3.5 w-3.5" />
                          </button>
                        </form>
                      </div>
                    )}
                  </div>
                </div>
              </article>
            );
          })}
        </div>
      )}

      <SafeLinkModal linkInfo={safeLinkInfo} onClose={closeSafeLink} />
      <ReportModal
        target={reportTarget}
        onClose={() => setReportTarget(null)}
        onSubmitted={() => showToast("Report submitted for moderation review.")}
      />
    </div>
  );
}
