import { useState } from "react";
import { Link } from "react-router-dom";
import {
  AlertTriangle,
  Bookmark,
  ExternalLink,
  Flag,
  FolderPlus,
  Heart,
  MapPin,
  MessageCircle,
  Send,
  ShoppingBag,
  Tag,
} from "lucide-react";
import api from "../api/client";

export function formatPrice(price, currency = "INR") {
  if (price === null || price === undefined) return null;
  const num = Number(price);
  if (Number.isNaN(num)) return null;
  const symbol = currency === "INR" ? "₹" : currency === "USD" ? "$" : `${currency} `;
  return `${symbol}${num.toLocaleString(undefined, { maximumFractionDigits: 2 })}`;
}

function formatRelativeDate(dateStr) {
  if (!dateStr) return "";
  const date = new Date(dateStr);
  const diffMs = Date.now() - date.getTime();
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return "just now";
  if (mins < 60) return `${mins}m ago`;
  const hrs = Math.floor(mins / 60);
  if (hrs < 24) return `${hrs}h ago`;
  const days = Math.floor(hrs / 24);
  if (days < 7) return `${days}d ago`;
  return date.toLocaleDateString(undefined, { month: "short", day: "numeric" });
}

export default function ProductCard({
  product,
  onSave,
  onLike,
  onAddToCart,
  onAddToCollection,
  onOpenSafeLink,
  onReport,
  onCommentAdded,
  canInteract = true,
}) {
  const link = product.primary_link;
  const formattedPrice = formatPrice(product.latest_observed_price, product.latest_currency || "INR");
  const [showComments, setShowComments] = useState(false);
  const [comments, setComments] = useState([]);
  const [loadingComments, setLoadingComments] = useState(false);
  const [commentText, setCommentText] = useState("");
  const [submittingComment, setSubmittingComment] = useState(false);

  const toggleComments = async () => {
    const next = !showComments;
    setShowComments(next);
    if (next && comments.length === 0) {
      setLoadingComments(true);
      try {
        const res = await api.get(`/products/${product.id}/comments`);
        setComments(res.data);
      } catch {
        setComments([]);
      } finally {
        setLoadingComments(false);
      }
    }
  };

  const handleCommentSubmit = async (e) => {
    e.preventDefault();
    if (!canInteract) {
      onCommentAdded?.(null, true);
      return;
    }
    const text = commentText.trim();
    if (!text) return;
    setSubmittingComment(true);
    try {
      await api.post(`/products/${product.id}/comments`, { content: text });
      setCommentText("");
      const res = await api.get(`/products/${product.id}/comments`);
      setComments(res.data);
      onCommentAdded?.(product.id, false);
    } finally {
      setSubmittingComment(false);
    }
  };

  const avatarInitial =
    (product.contributor_display_name || product.contributor_username || "U")
      .charAt(0)
      .toUpperCase();

  return (
    <article className="group flex flex-col overflow-hidden rounded-2xl border border-stone-200/90 bg-white shadow-sm transition-all duration-200 hover:-translate-y-0.5 hover:border-stone-300 hover:shadow-md">
      {/* Contributor Header */}
      <div className="flex items-center justify-between gap-2 px-4 py-3">
        <Link
          to={`/u/${product.contributor_username}`}
          className="flex min-w-0 items-center gap-2.5"
        >
          {product.contributor_avatar_url ? (
            <img
              src={product.contributor_avatar_url}
              alt={product.contributor_username}
              className="h-8 w-8 shrink-0 rounded-full object-cover"
            />
          ) : (
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-emerald-100 font-display text-xs font-bold text-emerald-900">
              {avatarInitial}
            </div>
          )}
          <div className="min-w-0">
            <p className="truncate text-xs font-semibold text-stone-900 hover:text-emerald-800">
              @{product.contributor_username}
            </p>
            <p className="text-[11px] text-stone-400">
              {formatRelativeDate(product.created_at)}
            </p>
          </div>
        </Link>

        {link && (
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full border border-stone-200 bg-stone-50 px-2.5 py-1 text-[11px] font-semibold text-stone-700">
            {link.is_suspicious && <AlertTriangle className="h-3 w-3 text-amber-600" />}
            {link.platform}
          </span>
        )}
      </div>

      {/* Product Image */}
      <Link
        to={`/products/${product.id}`}
        className="relative aspect-[4/3] w-full overflow-hidden bg-stone-100"
      >
        {product.image_url ? (
          <img
            src={product.image_url}
            alt={product.title}
            className="h-full w-full object-cover transition-transform duration-300 group-hover:scale-105"
            loading="lazy"
          />
        ) : (
          <div className="flex h-full w-full flex-col items-center justify-center bg-gradient-to-br from-emerald-50/80 to-stone-100 text-emerald-800/40">
            <Tag className="h-9 w-9" />
            <span className="mt-1.5 text-xs font-medium text-stone-400">
              {link?.domain || "Community Find"}
            </span>
          </div>
        )}
      </Link>

      {/* Card Body */}
      <div className="flex flex-1 flex-col p-4">
        <Link
          to={`/products/${product.id}`}
          className="font-display text-base font-bold leading-snug text-stone-900 line-clamp-2 hover:text-emerald-800"
        >
          {product.title}
        </Link>

        {product.description && (
          <p className="mt-1.5 text-xs leading-relaxed text-stone-600 line-clamp-2">
            {product.description}
          </p>
        )}

        {formattedPrice && (
          <div className="mt-3 rounded-xl border border-emerald-100 bg-emerald-50/60 px-3 py-2">
            <div className="flex flex-wrap items-baseline justify-between gap-1">
              <span className="text-base font-bold text-emerald-800">{formattedPrice}</span>
              <span className="text-[10px] font-medium text-stone-500">
                Community reported — not independently verified
              </span>
            </div>
            {product.latest_location_pin && (
              <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-emerald-900">
                <MapPin className="h-3 w-3 shrink-0" />
                <span>Reported near {product.latest_location_pin}</span>
              </p>
            )}
          </div>
        )}

        {/* Social Engagement & Actions */}
        <div className="mt-auto pt-3">
          <div className="flex items-center justify-between gap-1 border-t border-stone-100 pt-3">
            <div className="flex items-center gap-1">
              {onLike && (
                <button
                  onClick={() => onLike(product)}
                  className={`inline-flex h-8 items-center gap-1 rounded-xl px-2.5 text-xs font-medium transition ${
                    product.is_liked
                      ? "bg-rose-50 text-rose-600"
                      : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                  }`}
                  title="Like find"
                >
                  <Heart className={`h-3.5 w-3.5 ${product.is_liked ? "fill-rose-600" : ""}`} />
                  <span>{product.likes_count || 0}</span>
                </button>
              )}

              <button
                onClick={toggleComments}
                className="inline-flex h-8 items-center gap-1 rounded-xl bg-stone-100 px-2.5 text-xs font-medium text-stone-700 transition hover:bg-stone-200"
                title="Comments"
              >
                <MessageCircle className="h-3.5 w-3.5" />
                <span>{product.comments_count || 0}</span>
              </button>

              <button
                onClick={() => onSave?.(product.id)}
                className={`inline-flex h-8 items-center gap-1 rounded-xl px-2.5 text-xs font-medium transition ${
                  product.is_saved
                    ? "bg-emerald-50 text-emerald-800"
                    : "bg-stone-100 text-stone-700 hover:bg-stone-200"
                }`}
                title="Save product"
              >
                <Bookmark className={`h-3.5 w-3.5 ${product.is_saved ? "fill-emerald-800" : ""}`} />
                <span>{product.saves_count || 0}</span>
              </button>
            </div>

            {onReport && (
              <button
                onClick={() => onReport({ type: "product", id: product.id })}
                className="inline-flex h-8 w-8 items-center justify-center rounded-xl text-stone-400 transition hover:bg-stone-100 hover:text-rose-600"
                title="Report product"
              >
                <Flag className="h-3.5 w-3.5" />
              </button>
            )}
          </div>

          <div className="mt-2.5 flex items-center gap-1.5">
            <button
              onClick={() => onAddToCart?.(product.id)}
              className="flex h-9 flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl bg-emerald-800 px-3 text-xs font-semibold text-white transition hover:bg-emerald-900"
            >
              <ShoppingBag className="h-3.5 w-3.5 shrink-0" />
              <span>Add to List</span>
            </button>

            {onAddToCollection && (
              <button
                onClick={() => onAddToCollection(product)}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-stone-200 text-stone-600 transition hover:bg-stone-50"
                title="Add to collection"
              >
                <FolderPlus className="h-4 w-4" />
              </button>
            )}

            {link && (
              <button
                onClick={() => onOpenSafeLink?.(product.id)}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-stone-200 text-stone-600 transition hover:bg-stone-50"
                title={`Open on ${link.domain}`}
              >
                <ExternalLink className="h-4 w-4" />
              </button>
            )}
          </div>

          {showComments && (
            <div className="mt-3 space-y-2 rounded-xl bg-stone-50 p-3">
              {loadingComments ? (
                <p className="text-xs text-stone-400">Loading comments...</p>
              ) : comments.length === 0 ? (
                <p className="text-xs text-stone-500">No comments yet. Be the first!</p>
              ) : (
                <div className="max-h-32 space-y-1.5 overflow-y-auto">
                  {comments.map((c) => (
                    <div key={c.id} className="text-xs leading-snug">
                      <span className="font-semibold text-stone-900">@{c.username}</span>{" "}
                      <span className="text-stone-700">{c.content}</span>
                    </div>
                  ))}
                </div>
              )}
              <form onSubmit={handleCommentSubmit} className="flex gap-1.5">
                <input
                  type="text"
                  value={commentText}
                  onChange={(e) => setCommentText(e.target.value)}
                  placeholder="Write a comment..."
                  className="min-w-0 flex-1 rounded-lg border border-stone-200 bg-white px-2.5 py-1.5 text-xs focus:border-emerald-700 focus:outline-none"
                />
                <button
                  type="submit"
                  disabled={submittingComment}
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-emerald-800 text-white hover:bg-emerald-900 disabled:opacity-50"
                  aria-label="Send comment"
                >
                  <Send className="h-3 w-3" />
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </article>
  );
}
