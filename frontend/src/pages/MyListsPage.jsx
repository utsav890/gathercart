import { useCallback, useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ExternalLink,
  FolderPlus,
  Minus,
  Plus,
  Share2,
  ShoppingBag,
  Trash2,
  Users,
} from "lucide-react";
import api from "../api/client";
import AddToCollectionModal from "../components/AddToCollectionModal";
import { formatPrice } from "../components/ProductCard";
import SafeLinkModal from "../components/SafeLinkModal";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";

export default function MyListsPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const [tab, setTab] = useState("cart"); // cart | shared
  const [cart, setCart] = useState(null);
  const [lists, setLists] = useState([]);
  const [loading, setLoading] = useState(true);
  const [newListTitle, setNewListTitle] = useState("");
  const [joinCode, setJoinCode] = useState("");
  const [collectionProduct, setCollectionProduct] = useState(null);
  const [toast, setToast] = useState("");

  const showToast = (msg) => {
    setToast(msg);
    setTimeout(() => setToast(""), 2500);
  };

  const loadData = useCallback(async () => {
    if (!user) {
      setLoading(false);
      return;
    }
    setLoading(true);
    try {
      const [cartRes, listsRes] = await Promise.all([api.get("/cart"), api.get("/lists")]);
      setCart(cartRes.data);
      setLists(listsRes.data);
    } finally {
      setLoading(false);
    }
  }, [user]);

  useEffect(() => {
    loadData();
  }, [loadData]);

  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-sm">
        <ShoppingBag className="mx-auto h-10 w-10 text-emerald-800/70" />
        <h1 className="mt-3 font-display text-xl font-bold text-stone-900">
          Your Organizer Cart & Shared Lists
        </h1>
        <p className="mt-2 text-sm text-stone-500">
          Sign in to organize products by store and collaborate on shopping lists with friends.
        </p>
        <Link
          to="/login"
          className="mt-5 inline-block rounded-xl bg-emerald-800 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900"
        >
          Sign in
        </Link>
      </div>
    );
  }

  const updateCartQty = async (itemId, qty) => {
    if (qty < 1) return;
    const res = await api.patch(`/cart/items/${itemId}`, { quantity: qty });
    setCart(res.data);
  };

  const removeCartItem = async (itemId) => {
    const res = await api.delete(`/cart/items/${itemId}`);
    setCart(res.data);
  };

  const convertCartToSharedList = async () => {
    const title = prompt("Name your new shared shopping list:", "My Shopping List");
    if (!title || !title.trim()) return;
    const res = await api.post("/cart/convert-to-list", { title: title.trim() });
    navigate(`/lists/${res.data.id}`);
  };

  const createSharedList = async (e) => {
    e.preventDefault();
    if (!newListTitle.trim()) return;
    const res = await api.post("/lists", { title: newListTitle.trim() });
    setNewListTitle("");
    navigate(`/lists/${res.data.id}`);
  };

  const handleJoinByCode = async (e) => {
    e.preventDefault();
    if (!joinCode.trim()) return;
    try {
      const res = await api.post(`/lists/join/${joinCode.trim()}`);
      setJoinCode("");
      navigate(`/lists/${res.data.id}`);
    } catch (err) {
      showToast(err.response?.data?.detail || "Invalid share code.");
    }
  };

  return (
    <div className="space-y-6">
      {toast && (
        <div className="fixed right-4 top-20 z-50 rounded-xl bg-emerald-900 px-4 py-2.5 text-sm font-medium text-white shadow-lg">
          {toast}
        </div>
      )}

      {/* Header & Tabs */}
      <section className="flex flex-col justify-between gap-4 rounded-3xl border border-stone-200 bg-white p-6 shadow-sm sm:flex-row sm:items-center">
        <div>
          <h1 className="font-display text-2xl font-bold text-stone-900">My Shopping Lists</h1>
          <p className="mt-1 text-sm text-stone-500">
            Organize finds by store in your personal cart, or collaborate on shared lists with friends.
          </p>
        </div>
        <div className="flex gap-2">
          <button
            onClick={() => setTab("cart")}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
              tab === "cart"
                ? "bg-emerald-800 text-white"
                : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
            }`}
          >
            Organizer Cart ({cart?.total_items || 0})
          </button>
          <button
            onClick={() => setTab("shared")}
            className={`rounded-full px-4 py-2 text-sm font-semibold transition ${
              tab === "shared"
                ? "bg-emerald-800 text-white"
                : "border border-stone-200 bg-white text-stone-700 hover:bg-stone-50"
            }`}
          >
            Shared Lists ({lists.length})
          </button>
        </div>
      </section>

      {loading ? (
        <div className="h-56 animate-pulse rounded-3xl bg-stone-200/70" />
      ) : tab === "cart" ? (
        <section className="space-y-4">
          {cart && (
            <div className="flex flex-wrap items-center justify-between gap-3 rounded-2xl border border-emerald-200 bg-emerald-50/70 px-4 py-3 text-xs text-emerald-950">
              <span>{cart.disclaimer}</span>
              {cart.total_items > 0 && (
                <button
                  onClick={convertCartToSharedList}
                  className="inline-flex items-center gap-1.5 rounded-xl bg-emerald-800 px-3.5 py-2 text-xs font-semibold text-white hover:bg-emerald-900"
                >
                  <Share2 className="h-3.5 w-3.5" />
                  <span>Create Shared List from Cart</span>
                </button>
              )}
            </div>
          )}

          {!cart || cart.groups.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center">
              <ShoppingBag className="mx-auto h-9 w-9 text-emerald-800/50" />
              <p className="mt-2 font-display text-lg font-bold text-stone-800">
                Your Organizer Cart is empty
              </p>
              <p className="mt-1 text-sm text-stone-500">
                Tap "Add to List" on any product in the feed or Discover to organize it by store.
              </p>
              <Link
                to="/discover"
                className="mt-4 inline-block rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
              >
                Explore Products
              </Link>
            </div>
          ) : (
            <div className="space-y-5">
              {cart.groups.map((group) => (
                <div
                  key={group.platform}
                  className="overflow-hidden rounded-3xl border border-stone-200 bg-white shadow-sm"
                >
                  <div className="flex flex-wrap items-center justify-between gap-2 border-b border-stone-100 bg-stone-50/80 px-5 py-3.5">
                    <div className="flex items-center gap-2">
                      <span className="font-display text-base font-bold text-stone-900">
                        {group.platform}
                      </span>
                      <span className="rounded-full bg-stone-200/80 px-2.5 py-0.5 text-xs font-medium text-stone-700">
                        {group.items.length} {group.items.length === 1 ? "item" : "items"}
                      </span>
                    </div>
                    {group.estimated_subtotal !== null ? (
                      <div className="text-right">
                        <span className="text-sm font-bold text-emerald-800">
                          Est. {formatPrice(group.estimated_subtotal, group.currency)}
                        </span>
                        {group.unpriced_items_count > 0 && (
                          <p className="text-[11px] text-stone-500">
                            Excludes {group.unpriced_items_count} item(s) without reported price
                          </p>
                        )}
                      </div>
                    ) : (
                      <span className="text-xs text-stone-500">No reported prices for items</span>
                    )}
                  </div>

                  <div className="divide-y divide-stone-100">
                    {group.items.map((item) => (
                      <div
                        key={item.id}
                        className="flex flex-col justify-between gap-3 p-4 sm:flex-row sm:items-center"
                      >
                        <div className="flex items-center gap-3">
                          <Link
                            to={`/products/${item.product.id}`}
                            className="h-14 w-14 shrink-0 overflow-hidden rounded-xl bg-stone-100"
                          >
                            {item.product.image_url ? (
                              <img
                                src={item.product.image_url}
                                alt={item.product.title}
                                className="h-full w-full object-cover"
                              />
                            ) : (
                              <div className="flex h-full w-full items-center justify-center text-xs text-stone-400">
                                {group.platform}
                              </div>
                            )}
                          </Link>
                          <div>
                            <Link
                              to={`/products/${item.product.id}`}
                              className="font-semibold text-stone-900 hover:text-emerald-800"
                            >
                              {item.product.title}
                            </Link>
                            <div className="mt-0.5 flex flex-wrap items-center gap-2 text-xs text-stone-500">
                              {item.estimated_subtotal !== null ? (
                                <span className="font-semibold text-emerald-800">
                                  {formatPrice(item.estimated_subtotal, item.currency)} (community reported)
                                </span>
                              ) : (
                                <span>Price not reported</span>
                              )}
                            </div>
                          </div>
                        </div>

                        <div className="flex items-center gap-2 self-end sm:self-center">
                          <div className="flex items-center rounded-xl border border-stone-200">
                            <button
                              onClick={() => updateCartQty(item.id, item.quantity - 1)}
                              className="p-1.5 text-stone-600 hover:bg-stone-50"
                              aria-label="Decrease quantity"
                            >
                              <Minus className="h-3.5 w-3.5" />
                            </button>
                            <span className="px-2.5 text-xs font-semibold">{item.quantity}</span>
                            <button
                              onClick={() => updateCartQty(item.id, item.quantity + 1)}
                              className="p-1.5 text-stone-600 hover:bg-stone-50"
                              aria-label="Increase quantity"
                            >
                              <Plus className="h-3.5 w-3.5" />
                            </button>
                          </div>

                          <button
                            onClick={() => setCollectionProduct(item.product)}
                            className="rounded-xl border border-stone-200 p-2 text-stone-600 hover:bg-stone-50"
                            title="Move to collection"
                          >
                            <FolderPlus className="h-4 w-4" />
                          </button>

                          <button
                            onClick={() => openSafeLink(item.product.id)}
                            className="flex items-center gap-1 rounded-xl bg-emerald-800 px-3 py-2 text-xs font-semibold text-white hover:bg-emerald-900"
                          >
                            <span>Open</span>
                            <ExternalLink className="h-3.5 w-3.5" />
                          </button>

                          <button
                            onClick={() => removeCartItem(item.id)}
                            className="rounded-xl p-2 text-stone-400 hover:bg-rose-50 hover:text-rose-600"
                            title="Remove"
                          >
                            <Trash2 className="h-4 w-4" />
                          </button>
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          )}
        </section>
      ) : (
        <section className="space-y-5">
          {/* Create or Join Shared List */}
          <div className="grid gap-4 md:grid-cols-2">
            <form
              onSubmit={createSharedList}
              className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm"
            >
              <label className="block text-xs font-bold uppercase tracking-wider text-stone-600">
                Create a Shared List
              </label>
              <div className="mt-2 flex gap-2">
                <input
                  type="text"
                  value={newListTitle}
                  onChange={(e) => setNewListTitle(e.target.value)}
                  placeholder="e.g. Hostel Essentials, Room Setup"
                  className="flex-1 rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
                />
                <button
                  type="submit"
                  className="rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
                >
                  Create
                </button>
              </div>
            </form>

            <form
              onSubmit={handleJoinByCode}
              className="rounded-2xl border border-stone-200 bg-white p-4 shadow-sm"
            >
              <label className="block text-xs font-bold uppercase tracking-wider text-stone-600">
                Join with Invite Code
              </label>
              <div className="mt-2 flex gap-2">
                <input
                  type="text"
                  value={joinCode}
                  onChange={(e) => setJoinCode(e.target.value)}
                  placeholder="Paste share code..."
                  className="flex-1 rounded-xl border border-stone-200 px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
                />
                <button
                  type="submit"
                  className="rounded-xl border border-emerald-800 px-4 py-2 text-sm font-semibold text-emerald-800 hover:bg-emerald-50"
                >
                  Join
                </button>
              </div>
            </form>
          </div>

          {lists.length === 0 ? (
            <div className="rounded-3xl border border-dashed border-stone-300 bg-white p-10 text-center">
              <Users className="mx-auto h-9 w-9 text-emerald-800/50" />
              <p className="mt-2 font-display text-lg font-bold text-stone-800">
                No shared shopping lists yet
              </p>
              <p className="mt-1 text-sm text-stone-500">
                Create a list for groceries, travel, or dorm setup and invite friends!
              </p>
            </div>
          ) : (
            <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
              {lists.map((slist) => (
                <Link
                  key={slist.id}
                  to={`/lists/${slist.id}`}
                  className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm transition hover:-translate-y-0.5 hover:border-emerald-700 hover:shadow-md"
                >
                  <div className="flex items-center justify-between">
                    <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-[11px] font-semibold capitalize text-emerald-800">
                      {slist.my_role}
                    </span>
                    <span className="text-xs text-stone-500">
                      {slist.members_count} {slist.members_count === 1 ? "member" : "members"}
                    </span>
                  </div>
                  <h2 className="mt-3 font-display text-lg font-bold text-stone-900">
                    {slist.title}
                  </h2>
                  {slist.description && (
                    <p className="mt-1 text-xs text-stone-500 line-clamp-2">{slist.description}</p>
                  )}
                  <div className="mt-4 flex items-center justify-between border-t border-stone-100 pt-3 text-xs text-stone-500">
                    <span>
                      {slist.completed_count}/{slist.items_count} completed
                    </span>
                    <span className="font-mono text-[11px] text-stone-400">
                      Code: {slist.share_code}
                    </span>
                  </div>
                </Link>
              ))}
            </div>
          )}
        </section>
      )}

      <SafeLinkModal linkInfo={safeLinkInfo} onClose={closeSafeLink} />
      <AddToCollectionModal
        product={collectionProduct}
        onClose={() => setCollectionProduct(null)}
        onAdded={showToast}
      />
    </div>
  );
}
