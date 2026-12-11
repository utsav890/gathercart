import { useCallback, useEffect, useState } from "react";
import { Link } from "react-router-dom";
import {
  Clock,
  Compass,
  Flame,
  FolderHeart,
  Headphones,
  Laptop,
  MapPin,
  PlusCircle,
  Search,
  ShoppingBasket,
  Smartphone,
  Sparkles,
  Users,
  X,
} from "lucide-react";
import api from "../api/client";
import AddToCollectionModal from "../components/AddToCollectionModal";
import ProductCard, { ProductCardSkeleton } from "../components/ProductCard";
import ReportModal from "../components/ReportModal";
import SafeLinkModal from "../components/SafeLinkModal";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";
import { useUserLocation } from "../hooks/useUserLocation";
import { useToast } from "../context/ToastContext";

const PLATFORMS = ["All", "Amazon", "Flipkart", "Zepto", "Blinkit", "Myntra", "Nykaa", "Other"];
const POPULAR_CATEGORIES = [
  { label: "Groceries", sub: "Blinkit & Zepto", slug: "groceries-essentials", icon: ShoppingBasket },
  { label: "Electronics", sub: "Amazon & Flipkart", slug: "electronics-gadgets", icon: Laptop },
  { label: "Home & Kitchen", sub: "Daily essentials", slug: "home-kitchen", icon: Smartphone },
  { label: "Beauty & Care", sub: "Top community picks", slug: "beauty-personal-care", icon: Headphones },
];

export default function DiscoverPage() {
  const { user } = useAuth();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const {
    location: userLocation,
    detecting: detectingLocation,
    locationError,
    detectLocation,
    saveLocation,
    clearLocation,
  } = useUserLocation();
  const { success: showToast, error: showError, warning: showWarning } = useToast();

  const [categories, setCategories] = useState([]);
  const [collections, setCollections] = useState([]);

  // Discovery sections state (backed by real API data)
  const [trendingProducts, setTrendingProducts] = useState([]);
  const [recentProducts, setRecentProducts] = useState([]);
  const [friendsProducts, setFriendsProducts] = useState([]);
  const [filteredProducts, setFilteredProducts] = useState([]);

  // Toolbar filters
  const [q, setQ] = useState("");
  const [category, setCategory] = useState("");
  const [platform, setPlatform] = useState("");
  const [locationFilter, setLocationFilter] = useState("");
  const [sort, setSort] = useState("recent");

  const [loading, setLoading] = useState(true);
  const [collectionProduct, setCollectionProduct] = useState(null);
  const [reportTarget, setReportTarget] = useState(null);

  const hasActiveFilters = Boolean(q.trim() || category || platform || locationFilter.trim());

  useEffect(() => {
    api.get("/products/categories").then((res) => setCategories(res.data)).catch(() => {});
    api.get("/collections?scope=all").then((res) => setCollections(res.data.slice(0, 4))).catch(() => {});
  }, []);

  const loadDiscovery = useCallback(async () => {
    setLoading(true);
    try {
      if (hasActiveFilters) {
        const params = { sort, limit: 30 };
        if (q.trim()) params.q = q.trim();
        if (category) params.category = category;
        if (platform) params.platform = platform;
        if (locationFilter.trim()) params.location = locationFilter.trim();
        const res = await api.get("/products", { params });
        setFilteredProducts(res.data);
      } else {
        const requests = [
          api.get("/products", { params: { sort: "popular", limit: 6 } }),
          api.get("/products", { params: { sort: "recent", limit: 9 } }),
        ];
        if (user) {
          requests.push(api.get("/products", { params: { following_only: true, limit: 6 } }));
        }
        const [trendingRes, recentRes, friendsRes] = await Promise.all(requests);
        setTrendingProducts(trendingRes.data);
        setRecentProducts(recentRes.data);
        setFriendsProducts(friendsRes ? friendsRes.data : []);
      }
    } catch {
      setFilteredProducts([]);
      setTrendingProducts([]);
      setRecentProducts([]);
      setFriendsProducts([]);
    } finally {
      setLoading(false);
    }
  }, [hasActiveFilters, q, category, platform, locationFilter, sort, user]);

  useEffect(() => {
    const t = setTimeout(loadDiscovery, 200);
    return () => clearTimeout(t);
  }, [loadDiscovery]);

  const updateProductInLists = (productId, updater) => {
    const mapList = (list) => list.map((p) => (p.id === productId ? updater(p) : p));
    setFilteredProducts(mapList);
    setTrendingProducts(mapList);
    setRecentProducts(mapList);
    setFriendsProducts(mapList);
  };

  const handleSave = async (productId) => {
    if (!user) return showWarning("Sign in to save products.");
    try {
      const res = await api.post(`/products/${productId}/save`);
      updateProductInLists(productId, (p) => ({
        ...p,
        is_saved: res.data.saved,
        saves_count: res.data.saves_count,
      }));
      showToast(res.data.saved ? "Saved to your collection!" : "Removed from saved.");
    } catch {
      showError("Could not save product.");
    }
  };

  const handleLike = async (product) => {
    if (!user) return showWarning("Sign in to like finds.");
    if (!product.primary_post_id) {
      return showWarning("Likes are available on community feed posts.");
    }
    try {
      const res = await api.post(`/posts/${product.primary_post_id}/like`);
      updateProductInLists(product.id, (p) => ({
        ...p,
        is_liked: res.data.liked,
        likes_count: res.data.likes_count,
      }));
    } catch {
      showError("Could not like this find.");
    }
  };

  const handleCommentAdded = (productId, needsAuth) => {
    if (needsAuth) return showWarning("Sign in to comment.");
    if (productId) {
      updateProductInLists(productId, (p) => ({
        ...p,
        comments_count: (p.comments_count || 0) + 1,
      }));
    }
  };

  const handleAddToCart = async (productId) => {
    if (!user) return showWarning("Sign in to add items to your list.");
    try {
      await api.post("/cart/items", { product_id: productId, quantity: 1 });
      showToast("Added to your Organizer Cart!");
    } catch {
      showError("Could not add to cart.");
    }
  };

  const clearFilters = () => {
    setQ("");
    setCategory("");
    setPlatform("");
    setLocationFilter("");
    setSort("recent");
  };

  const renderProductGrid = (items) => (
    <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
      {items.map((product) => (
        <ProductCard
          key={product.id}
          product={product}
          canInteract={Boolean(user)}
          onSave={handleSave}
          onLike={handleLike}
          onAddToCart={handleAddToCart}
          onAddToCollection={(p) =>
            user ? setCollectionProduct(p) : showWarning("Sign in to organize collections.")
          }
          onOpenSafeLink={openSafeLink}
          onReport={(t) =>
            user ? setReportTarget(t) : showWarning("Sign in to report products.")
          }
          onCommentAdded={handleCommentAdded}
        />
      ))}
    </div>
  );

  const noProductsAtAll = !hasActiveFilters && !loading && recentProducts.length === 0;

  return (
    <div className="space-y-8">
      {/* Popular Categories */}
      <section className="space-y-4">
        <h2 className="font-display text-lg font-bold text-surface-900">Popular categories</h2>
        <div className="grid grid-cols-2 gap-3 md:grid-cols-4 md:gap-4">
          {POPULAR_CATEGORIES.map(({ label, sub, slug, icon: Icon }) => {
            const active = category === slug;
            return (
              <button
                key={label}
                type="button"
                onClick={() => setCategory(active ? "" : slug)}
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

      {/* Discover Header & Toolbar */}
      <section className="rounded-3xl border border-surface-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-end">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-success-50 px-3 py-1 text-xs font-semibold text-success-800">
              <Compass className="h-3.5 w-3.5" aria-hidden="true" /> Social Discovery
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold tracking-tight text-surface-900 sm:text-3xl">
              Discover Community Finds
            </h1>
            <p className="mt-1 text-sm text-surface-500">
              Real product links, community-reported prices, and curated collections from friends.
            </p>
          </div>
          <Link
            to="/share"
            className="inline-flex shrink-0 items-center justify-center gap-2 whitespace-nowrap rounded-2xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white shadow-sm transition-all hover:bg-brand-800"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            <span>Share a Find</span>
          </Link>
        </div>

        {/* Search, Store Filter, Sort */}
        <div className="mt-5 grid grid-cols-1 gap-3 sm:grid-cols-12">
          <div className="relative sm:col-span-6">
            <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-surface-400" aria-hidden="true" />
            <input
              type="search"
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search products, brands, or tags..."
              className="h-11 w-full rounded-2xl border border-surface-200 bg-surface-50/70 pl-10 pr-4 text-sm transition-all focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            />
          </div>

          <div className="sm:col-span-3">
            <select
              aria-label="Filter by store"
              value={platform}
              onChange={(e) => setPlatform(e.target.value)}
              className="h-11 w-full rounded-2xl border border-surface-200 bg-white px-3.5 text-sm text-surface-700 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            >
              {PLATFORMS.map((pl) => (
                <option key={pl} value={pl === "All" ? "" : pl}>
                  {pl === "All" ? "All Stores" : pl}
                </option>
              ))}
            </select>
          </div>

          <div className="sm:col-span-3">
            <select
              aria-label="Sort products"
              value={sort}
              onChange={(e) => setSort(e.target.value)}
              className="h-11 w-full rounded-2xl border border-surface-200 bg-white px-3.5 text-sm text-surface-700 focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
            >
              <option value="recent">Recently Shared</option>
              <option value="popular">Trending & Most Saved</option>
            </select>
          </div>
        </div>

        {/* Location Availability Bar */}
        <div className="mt-3 flex flex-wrap items-center gap-2 rounded-2xl border border-surface-200/80 bg-surface-50/70 px-3.5 py-2.5 text-xs">
          <MapPin className="h-4 w-4 shrink-0 text-success-800" aria-hidden="true" />
          <span className="font-semibold text-surface-700">Local availability:</span>
          <input
            type="text"
            value={locationFilter}
            onChange={(e) => {
              setLocationFilter(e.target.value);
              saveLocation({ pin: e.target.value, city: "", label: e.target.value });
            }}
            placeholder={userLocation.pin ? `PIN ${userLocation.pin}` : "Enter PIN or city (e.g. 560001)"}
            className="min-w-[170px] flex-1 rounded-xl border border-surface-200 bg-white px-2.5 py-1.5 text-xs focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20 sm:max-w-xs"
          />
          <button
            type="button"
            disabled={detectingLocation}
            onClick={async () => {
              const detected = await detectLocation();
              if (detected) {
                const val = detected.pin || detected.city || "";
                setLocationFilter(val);
                showToast(`Location set to ${detected.label}`);
              }
            }}
            className="shrink-0 rounded-xl bg-brand-700 px-3 py-1.5 font-semibold text-white transition-colors hover:bg-brand-800 disabled:opacity-50 disabled:cursor-not-allowed"
          >
            {detectingLocation ? "Detecting..." : "Detect my PIN"}
          </button>
          {(locationFilter || userLocation.pin) && (
            <button
              type="button"
              onClick={() => {
                setLocationFilter("");
                clearLocation();
              }}
              className="text-surface-500 hover:text-surface-800 hover:underline"
            >
              Reset
            </button>
          )}
          {locationError && <span className="text-warning-700">{locationError}</span>}
        </div>

        {/* Horizontally Scrollable Category Chips */}
        <div className="scrollbar-hide -mx-1 mt-4 flex flex-nowrap items-center gap-2 overflow-x-auto px-1 py-1">
          <button
            onClick={() => setCategory("")}
            className={`shrink-0 whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
              category === ""
                ? "bg-brand-700 text-white shadow-sm"
                : "border border-surface-200 bg-surface-50 text-surface-700 hover:bg-surface-100"
            }`}
          >
            All Categories
          </button>
          {categories.map((c) => (
            <button
              key={c.id}
              onClick={() => setCategory(c.slug)}
              className={`shrink-0 whitespace-nowrap rounded-full px-4 py-1.5 text-xs font-semibold transition-all ${
                category === c.slug
                  ? "bg-brand-700 text-white shadow-sm"
                  : "border border-surface-200 bg-surface-50 text-surface-700 hover:bg-surface-100"
              }`}
            >
              {c.name}
            </button>
          ))}
        </div>

        {hasActiveFilters && (
          <div className="mt-3 flex items-center justify-between border-t border-surface-100 pt-3 text-xs text-surface-500">
            <span>
              Showing filtered results
              {q.trim() ? ` for "${q.trim()}"` : ""}
              {platform ? ` on ${platform}` : ""}
            </span>
            <button
              onClick={clearFilters}
              className="inline-flex items-center gap-1 font-semibold text-brand-700 hover:underline"
            >
              <X className="h-3.5 w-3.5" aria-hidden="true" />
              Clear filters
            </button>
          </div>
        )}
      </section>

      {/* Main Content Area */}
      {loading ? (
        <div className="grid grid-cols-1 gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {[1, 2, 3].map((n) => (
            <ProductCardSkeleton key={n} />
          ))}
        </div>
      ) : hasActiveFilters ? (
        /* Filtered Results or Empty State B */
        <section className="space-y-4">
          {filteredProducts.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center">
              <Search className="mx-auto h-9 w-9 text-surface-400" aria-hidden="true" />
              <h2 className="mt-3 font-display text-lg font-bold text-surface-900">
                No products match your search.
              </h2>
              <p className="mt-1 text-sm text-surface-500">
                Try adjusting your keywords, store filter, or category selection.
              </p>
              <button
                onClick={clearFilters}
                className="mt-4 inline-flex items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white hover:bg-brand-800"
              >
                Clear filters
              </button>
            </div>
          ) : (
            renderProductGrid(filteredProducts)
          )}
        </section>
      ) : noProductsAtAll ? (
        /* Empty State A: No community products exist */
        <section className="rounded-3xl border border-dashed border-surface-300 bg-white p-12 text-center">
          <Sparkles className="mx-auto h-10 w-10 text-brand-700/60" aria-hidden="true" />
          <h2 className="mt-3 font-display text-xl font-bold text-surface-900">
            Be the first to share something worth discovering.
          </h2>
          <p className="mx-auto mt-1.5 max-w-md text-sm text-surface-500">
            Share a useful product link from any store, add optional price observations, and help friends shop smarter together.
          </p>
          <Link
            to="/share"
            className="mt-5 inline-flex items-center gap-2 rounded-2xl bg-brand-700 px-5 py-2.5 text-sm font-semibold text-white shadow-sm hover:bg-brand-800"
          >
            <PlusCircle className="h-4 w-4" aria-hidden="true" />
            <span>Share a Product</span>
          </Link>
        </section>
      ) : (
        /* Structured Discovery Sections (backed by real data) */
        <div className="space-y-10">
          {/* 1. Trending Finds */}
          {trendingProducts.length > 0 && (
            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 font-display text-xl font-bold text-surface-900">
                  <Flame className="h-5 w-5 text-success-700" aria-hidden="true" />
                  <span>Trending Finds</span>
                </h2>
                <button
                  onClick={() => setSort("popular")}
                  className="text-xs font-semibold text-brand-700 hover:underline"
                >
                  Most engaged
                </button>
              </div>
              {renderProductGrid(trendingProducts)}
            </section>
          )}

          {/* 2. Friends Are Sharing (or Empty State C for signed-in users with no followed activity) */}
          {user && (
            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 font-display text-xl font-bold text-surface-900">
                  <Users className="h-5 w-5 text-success-700" aria-hidden="true" />
                  <span>Friends Are Sharing</span>
                </h2>
              </div>
              {friendsProducts.length > 0 ? (
                renderProductGrid(friendsProducts)
              ) : (
                <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-8 text-center">
                  <Users className="mx-auto h-8 w-8 text-success-700/50" aria-hidden="true" />
                  <h3 className="mt-2 font-display text-base font-bold text-surface-900">
                    Find people whose shopping discoveries you enjoy.
                  </h3>
                  <p className="mt-1 text-sm text-surface-500">
                    Tap any contributor's username on a product card to view their profile and follow their finds.
                  </p>
                  <Link
                    to="/"
                    className="mt-4 inline-flex items-center gap-1.5 rounded-xl border border-brand-700 px-4 py-2 text-xs font-semibold text-brand-700 hover:bg-brand-50"
                  >
                    Explore Community Feed
                  </Link>
                </div>
              )}
            </section>
          )}

          {/* 3. Recently Shared */}
          {recentProducts.length > 0 && (
            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 font-display text-xl font-bold text-surface-900">
                  <Clock className="h-5 w-5 text-success-700" aria-hidden="true" />
                  <span>Recently Shared</span>
                </h2>
              </div>
              {renderProductGrid(recentProducts)}
            </section>
          )}

          {/* 4. Discover by Category */}
          {categories.length > 0 && (
            <section className="space-y-4">
              <h2 className="font-display text-xl font-bold text-surface-900">
                Discover by Category
              </h2>
              <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
                {categories.map((c) => (
                  <button
                    key={c.id}
                    onClick={() => setCategory(c.slug)}
                    className="flex flex-col items-start rounded-2xl border border-surface-200 bg-white p-4 text-left shadow-sm transition-all hover:-translate-y-0.5 hover:border-brand-700 hover:shadow-md"
                  >
                    <span className="font-display text-sm font-bold text-surface-900">{c.name}</span>
                    <span className="mt-1 text-xs font-medium text-brand-700">Browse finds →</span>
                  </button>
                ))}
              </div>
            </section>
          )}

          {/* 5. Popular Collections */}
          {collections.length > 0 && (
            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h2 className="flex items-center gap-2 font-display text-xl font-bold text-surface-900">
                  <FolderHeart className="h-5 w-5 text-success-700" aria-hidden="true" />
                  <span>Popular Collections</span>
                </h2>
                <Link to="/collections" className="text-xs font-semibold text-brand-700 hover:underline">
                  View all
                </Link>
              </div>
              <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 lg:grid-cols-4">
                {collections.map((col) => (
                  <Link
                    key={col.id}
                    to={`/collections/${col.id}`}
                    className="flex flex-col justify-between rounded-2xl border border-surface-200 bg-white p-4 shadow-sm transition-all hover:-translate-y-0.5 hover:border-brand-700 hover:shadow-md"
                  >
                    <div>
                      <p className="font-display text-sm font-bold text-surface-900 line-clamp-1">
                        {col.title}
                      </p>
                      {col.description && (
                        <p className="mt-1 text-xs text-surface-500 line-clamp-2">{col.description}</p>
                      )}
                    </div>
                    <p className="mt-3 text-xs text-surface-500">
                      by @{col.owner_username} ·{" "}
                      <span className="font-semibold text-brand-700">{col.items_count} items</span>
                    </p>
                  </Link>
                ))}
              </div>
            </section>
          )}
        </div>
      )}

      <SafeLinkModal linkInfo={safeLinkInfo} onClose={closeSafeLink} />
      <AddToCollectionModal
        product={collectionProduct}
        onClose={() => setCollectionProduct(null)}
        onAdded={showToast}
      />
      <ReportModal
        target={reportTarget}
        onClose={() => setReportTarget(null)}
        onSubmitted={() => showToast("Report submitted for moderation review.")}
      />
    </div>
  );
}