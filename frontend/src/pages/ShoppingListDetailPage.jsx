import { useCallback, useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import {
  CheckCircle2,
  Circle,
  Copy,
  ExternalLink,
  MessageSquare,
  Minus,
  Plus,
  Send,
  Trash2,
  UserPlus,
} from "lucide-react";
import api from "../api/client";
import SafeLinkModal from "../components/SafeLinkModal";
import { useAuth } from "../context/AuthContext";
import { useSafeLink } from "../hooks/useSafeLink";
import { useToast } from "../context/ToastContext";

export default function ShoppingListDetailPage() {
  const { id } = useParams();
  const { user } = useAuth();
  const { safeLinkInfo, openSafeLink, closeSafeLink } = useSafeLink();
  const { success: showToast, error: showError, warning: showWarning } = useToast();
  const [list, setList] = useState(null);
  const [loading, setLoading] = useState(true);
  const [inviteIdent, setInviteIdent] = useState("");
  const [inviteRole, setInviteRole] = useState("editor");
  const [commentText, setCommentText] = useState({});
  const [productsForAdd, setProductsForAdd] = useState([]);
  const [selectedProductId, setSelectedProductId] = useState("");

  const loadList = useCallback(async () => {
    try {
      const res = await api.get(`/lists/${id}`);
      setList(res.data);
    } catch {
      setList(null);
    } finally {
      setLoading(false);
    }
  }, [id]);

  useEffect(() => {
    loadList();
    api.get("/products?limit=30").then((res) => setProductsForAdd(res.data)).catch(() => {});
  }, [loadList]);

  const handleInvite = async (e) => {
    e.preventDefault();
    if (!inviteIdent.trim()) return;
    try {
      await api.post(`/lists/${id}/invite`, { identifier: inviteIdent.trim(), role: inviteRole });
      setInviteIdent("");
      showToast("Collaborator invited!");
      loadList();
    } catch (err) {
      showError(err.response?.data?.detail || "Could not invite user.");
    }
  };

  const handleAddItem = async (e) => {
    e.preventDefault();
    if (!selectedProductId) return;
    try {
      await api.post(`/lists/${id}/items`, { product_id: selectedProductId, quantity: 1 });
      setSelectedProductId("");
      loadList();
    } catch {
      showError("Could not add item.");
    }
  };

  const handleUpdateItem = async (item, patch) => {
    try {
      await api.patch(`/lists/${id}/items/${item.id}`, {
        ...patch,
        expected_version: item.version,
      });
      loadList();
    } catch (err) {
      if (err.response?.status === 409) {
        showWarning("Updated by a collaborator! Refreshing latest state...");
        loadList();
      } else {
        showError(err.response?.data?.detail || "Could not update item.");
      }
    }
  };

  const handleRemoveItem = async (itemId) => {
    try {
      await api.delete(`/lists/${id}/items/${itemId}`);
      loadList();
    } catch (err) {
      showError(err.response?.data?.detail || "Permission denied.");
    }
  };

  const handleComment = async (e, itemId) => {
    e.preventDefault();
    const content = (commentText[itemId] || "").trim();
    if (!content) return;
    try {
      await api.post(`/lists/${id}/items/${itemId}/comments`, { content });
      setCommentText((prev) => ({ ...prev, [itemId]: "" }));
      loadList();
    } catch {
      showError("Could not add comment.");
    }
  };

  if (loading) return <div className="h-64 animate-pulse rounded-3xl bg-surface-200/70" />;
  if (!list) {
    return (
      <div className="rounded-3xl border border-surface-200 bg-white p-8 text-center">
        <p className="font-display text-lg font-bold text-surface-800">Shopping list unavailable</p>
      </div>
    );
  }

  const canEdit = ["owner", "editor"].includes(list.my_role);

  return (
    <div className="space-y-6">
      {/* List Header */}
      <section className="rounded-3xl border border-surface-200 bg-white p-6 shadow-sm">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-success-50 px-3 py-1 text-xs font-semibold text-success-800">
              Your role: {list.my_role}
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold text-surface-900">{list.title}</h1>
            {list.description && <p className="mt-1 text-sm text-surface-500">{list.description}</p>}
            <p className="mt-2 text-xs text-surface-500">
              Owner: @{list.owner_username} · {list.members.length} collaborators
            </p>
          </div>

          <button
            onClick={() => {
              navigator.clipboard?.writeText(list.share_code);
              showToast(`Share code "${list.share_code}" copied!`);
            }}
            className="flex items-center gap-1.5 rounded-xl border border-surface-200 px-3.5 py-2 text-xs font-semibold text-surface-700 transition-colors hover:bg-surface-50"
          >
            <Copy className="h-3.5 w-3.5" aria-hidden="true" />
            <span>Code: {list.share_code}</span>
          </button>
        </div>

        {/* Members */}
        <div className="mt-4 flex flex-wrap gap-2">
          {list.members.map((m) => (
            <span
              key={m.user_id}
              className="rounded-full bg-surface-100 px-3 py-1 text-xs font-medium text-surface-700"
            >
              @{m.username} ({m.role})
            </span>
          ))}
        </div>

        {/* Invite Form (Owner only) */}
        {list.my_role === "owner" && (
          <form onSubmit={handleInvite} className="mt-4 flex flex-wrap gap-2 border-t border-surface-100 pt-4">
            <input
              type="text"
              value={inviteIdent}
              onChange={(e) => setInviteIdent(e.target.value)}
              placeholder="Invite friend by username or email..."
              className="input flex-1 min-w-[200px]"
            />
            <select
              value={inviteRole}
              onChange={(e) => setInviteRole(e.target.value)}
              className="input bg-white min-w-[120px]"
            >
              <option value="editor">Editor</option>
              <option value="viewer">Viewer</option>
            </select>
            <button
              type="submit"
              className="flex items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-brand-800"
            >
              <UserPlus className="h-4 w-4" aria-hidden="true" />
              <span>Invite</span>
            </button>
          </form>
        )}
      </section>

      {/* Quick Add Product to List */}
      {canEdit && (
        <form
          onSubmit={handleAddItem}
          className="flex flex-wrap items-center gap-2 rounded-2xl border border-surface-200 bg-white p-4 shadow-sm"
        >
          <select
            value={selectedProductId}
            onChange={(e) => setSelectedProductId(e.target.value)}
            className="input flex-1 min-w-[220px] bg-white"
          >
            <option value="">Select a community product to add...</option>
            {productsForAdd.map((p) => (
              <option key={p.id} value={p.id}>
                {p.title} ({p.primary_link?.platform || "Store"})
              </option>
            ))}
          </select>
          <button
            type="submit"
            disabled={!selectedProductId}
            className="rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-brand-800 disabled:opacity-50"
          >
            Add Item
          </button>
        </form>
      )}

      {/* List Items */}
      <section className="space-y-3">
        {list.items.length === 0 ? (
          <div className="rounded-3xl border border-dashed border-surface-300 bg-white p-10 text-center">
            <p className="font-display text-base font-bold text-surface-800">No items in this list yet</p>
            <p className="mt-1 text-sm text-surface-500">
              Add a product above or invite friends to start collaborating!
            </p>
          </div>
        ) : (
          list.items.map((item) => {
            const canRemove =
              list.my_role === "owner" ||
              (list.my_role === "editor" && item.added_by_id === user?.id);

            return (
              <div
                key={item.id}
                className={`rounded-2xl border bg-white p-4 shadow-sm transition-all ${
                  item.is_completed ? "border-success-200 bg-success-50/30" : "border-surface-200"
                }`}
              >
                <div className="flex flex-col justify-between gap-3 sm:flex-row sm:items-center">
                  <div className="flex items-start gap-3">
                    <button
                      disabled={!canEdit}
                      onClick={() => handleUpdateItem(item, { is_completed: !item.is_completed })}
                      className="mt-0.5 text-success-800 disabled:opacity-50 transition-colors"
                      title={item.is_completed ? "Mark as needed" : "Mark as purchased"}
                      aria-label={item.is_completed ? "Mark as needed" : "Mark as purchased"}
                      aria-pressed={item.is_completed}
                    >
                      {item.is_completed ? (
                        <CheckCircle2 className="h-5 w-5 fill-success-800 text-white" aria-hidden="true" />
                      ) : (
                        <Circle className="h-5 w-5 text-surface-400" aria-hidden="true" />
                      )}
                    </button>
                    <div>
                      <Link
                        to={`/products/${item.product.id}`}
                        className={`font-semibold ${
                          item.is_completed ? "line-through text-surface-400" : "text-surface-900 hover:text-brand-700 transition-colors"
                        }`}
                      >
                        {item.product.title}
                      </Link>
                      <p className="text-xs text-surface-500">
                        {item.product.primary_link?.platform || "Store"} · Added by @{item.added_by_username}
                        {item.is_completed && item.completed_by_username
                          ? ` · Purchased by @${item.completed_by_username}`
                          : ""}
                      </p>
                    </div>
                  </div>

                  <div className="flex items-center gap-2 self-end sm:self-center">
                    <div className="flex items-center rounded-xl border border-surface-200">
                      <button
                        disabled={!canEdit || item.quantity <= 1}
                        onClick={() => handleUpdateItem(item, { quantity: item.quantity - 1 })}
                        className="p-1.5 text-surface-600 hover:bg-surface-100 disabled:opacity-40 transition-colors"
                        aria-label="Decrease quantity"
                      >
                        <Minus className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                      <span className="px-2.5 text-xs font-semibold">{item.quantity}</span>
                      <button
                        disabled={!canEdit}
                        onClick={() => handleUpdateItem(item, { quantity: item.quantity + 1 })}
                        className="p-1.5 text-surface-600 hover:bg-surface-100 disabled:opacity-40 transition-colors"
                        aria-label="Increase quantity"
                      >
                        <Plus className="h-3.5 w-3.5" aria-hidden="true" />
                      </button>
                    </div>

                    {item.product.primary_link && (
                      <button
                        onClick={() => openSafeLink(item.product.id)}
                        className="rounded-xl border border-surface-200 p-2 text-surface-600 transition-colors hover:bg-surface-50"
                        title="Open store link"
                        aria-label="Open store link"
                      >
                        <ExternalLink className="h-4 w-4" aria-hidden="true" />
                      </button>
                    )}

                    {canRemove && (
                      <button
                        onClick={() => handleRemoveItem(item.id)}
                        className="rounded-xl p-2 text-surface-400 transition-colors hover:bg-danger-50 hover:text-danger-600"
                        title="Remove item"
                        aria-label="Remove item"
                      >
                        <Trash2 className="h-4 w-4" aria-hidden="true" />
                      </button>
                    )}
                  </div>
                </div>

                {/* Item Comments */}
                <div className="mt-3 space-y-2 border-t border-surface-100 pt-3">
                  {item.comments.map((c) => (
                    <div key={c.id} className="flex items-center gap-1.5 text-xs text-surface-600">
                      <MessageSquare className="h-3 w-3 text-surface-400" aria-hidden="true" />
                      <span className="font-semibold text-surface-900">@{c.username}:</span>
                      <span>{c.content}</span>
                    </div>
                  ))}
                  <form onSubmit={(e) => handleComment(e, item.id)} className="flex gap-2">
                    <input
                      type="text"
                      value={commentText[item.id] || ""}
                      onChange={(e) => setCommentText((prev) => ({ ...prev, [item.id]: e.target.value }))}
                      placeholder="Add a note or comment..."
                      className="input flex-1 bg-surface-50/60"
                    />
                    <button
                      type="submit"
                      className="rounded-xl bg-surface-100 px-3 py-1.5 text-surface-700 transition-colors hover:bg-surface-200"
                    >
                      <Send className="h-3.5 w-3.5" aria-hidden="true" />
                    </button>
                  </form>
                </div>
              </div>
            );
          })
        )}
      </section>

      <SafeLinkModal linkInfo={safeLinkInfo} onClose={closeSafeLink} />
    </div>
  );
}