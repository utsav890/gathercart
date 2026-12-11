import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ArrowRight,
  Bookmark,
  Clock,
  ExternalLink,
  Flag,
  Heart,
  Link2,
  MapPin,
  MessageCircle,
  PlusCircle,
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
  const [recentSearches, setRecentSearches] = useState(() => {
    try {
      const saved = localStorage.getItem(RECENT_SEARCHES_KEY);
      return saved ? JSON.parse(saved) : [];
    } catch {
      return [];
    }
  });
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
  }, []);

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
      <section className="rounded-3xl border border-emerald-900/10 bg-gradient-to-br from-white via-[#FAF8F5] to-emerald-50/40 p-5 shadow-sm sm:p-7">
        <div className="flex flex-col justify-between gap-4 sm:flex-row sm:items-start">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-emerald-900 px-3 py-1 text-xs font-semibold text-white">
              <Sparkles className="h-3.5 w-3.5 text-[#D6B878]" /> GatherCart AI Search
            </span>
            <h1 className="mt-2.5 font-display text-2xl font-bold tracking-tight text-stone-900 sm:text-3xl">
              Discover products. Compare verified prices.
            </h1>
            <p className="mt-1 text-sm text-stone-600">
              Compare prices across multiple shopping platforms with AI.
            </p>
          </div>
          <Link
            to="/share"
            className="inline-flex shrink-0 items-center justify-center gap-2 rounded-2xl border border-emerald-800/20 bg-white px-4 py-2.5 text-sm font-semibold text-emerald-900 shadow-sm transition hover:bg-emerald-50"
          >
            <PlusCircle className="h-4 w-4" />
            <span>Share a Product</span>
          </Link>
        </div>

        <form
          onSubmit={(e) => {
            e.preventDefault();
            const q = searchInput.trim();
            if (!q) return;
            const nextRecent = [q, ...recentSearches.filter((item) => item !== q)].slice(0, 5);
            setRecentSearches(nextRecent);
            try {
              localStorage.setItem(RECENT_SEARCHES_KEY, JSON.stringify(nextRecent));
            } catch {
              // ignore storage errors
            }
            navigate(`/search?q=${encodeURIComponent(q)}`);
          }}
          className="mt-5"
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
                onChange={(e) => setSearchInput(e.target.value)}
                placeholder="Search any product or paste a shopping link..."
                aria-label="Search any product or paste a shopping link"
                className="w-full rounded-2xl border border-stone-200 bg-white py-3.5 pl-12 pr-24 text-sm text-stone-900 shadow-sm outline-none transition placeholder:text-stone-400 focus:border-emerald-700 focus:ring-2 focus:ring-emerald-700/15"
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
            </div>
            <button
              type="submit"
              disabled={!searchInput.trim()}
              className="inline-flex items-center justify-center gap-2 rounded-2xl bg-[#075B46] px-6 py-3.5 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-950 disabled:cursor-not-allowed disabled:opacity-50"
            >
              <span>Search</span>
              <ArrowRight className="h-4 w-4" />
            </button>
          </div>
        </form>

        <div className="mt-3 flex flex-wrap items-center gap-2">
          <span className="inline-flex items-center gap-1 rounded-full bg-emerald-50 px-2.5 py-1 text-xs font-medium text-emerald-900">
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
          <span className="text-xs font-medium text-stone-500">Try:</span>
          {SEARCH_SUGGESTIONS.map((suggestion) => (
            <button
              key={suggestion}
              type="button"
              onClick={() => navigate(`/search?q=${encodeURIComponent(suggestion)}`)}
              className="rounded-full border border-stone-200 bg-white px-3 py-1 text-xs font-medium text-stone-700 transition hover:border-emerald-700/40 hover:bg-emerald-50/50 hover:text-emerald-900"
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
                  onClick={() => navigate(`/search?q=${encodeURIComponent(item)}`)}
                  className="rounded-full bg-stone-100 px-2.5 py-1 text-xs text-stone-600 transition hover:bg-stone-200"
                >
                  {item.length > 32 ? `${item.slice(0, 32)}...` : item}
                </button>
              ))}
            </>
          )}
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

      {/* Feed Posts */}
      {loading ? (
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
                <Link to={`/products/${prod.id}`} className="relative aspect-[16/10] w-full bg-stone-100">
                  {prod.image_url ? (
                    <img
                      src={prod.image_url}
                      alt={prod.title}
                      className="h-full w-full object-cover"
                      loading="lazy"
                    />
                  ) : (
                    <div className="flex h-full w-full items-center justify-center bg-gradient-to-br from-emerald-50 to-stone-100 text-sm font-medium text-stone-400">
                      {link?.domain || "Shared Product"}
                    </div>
                  )}
                </Link>

                {/* Content */}
                <div className="flex flex-1 flex-col p-4">
                  <Link
                    to={`/products/${prod.id}`}
                    className="font-display text-lg font-bold text-stone-900 hover:text-emerald-800"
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
