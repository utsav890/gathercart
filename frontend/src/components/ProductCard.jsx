import { useState, useCallback } from "react";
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
  Share2,
} from "lucide-react";
import api from "../api/client";
import SafeProductImage from "./SafeProductImage";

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

function ProductCardSkeleton() {
  return (
    <article className="group flex flex-col overflow-hidden rounded-3xl border border-surface-200 bg-white shadow-sm animate-pulse">
      <div className="px-4 py-3 space-y-2">
        <div className="flex items-center gap-2.5">
          <div className="skeleton-avatar h-8 w-8" />
          <div className="flex-1 space-y-1">
            <div className="skeleton-title w-24" />
            <div className="skeleton-text w-20" />
          </div>
          <div className="skeleton h-5 w-16 rounded-full" />
        </div>
      </div>
      <div className="skeleton-card" />
      <div className="flex flex-1 flex-col p-4 space-y-3">
        <div className="skeleton-title w-3/4" />
        <div className="skeleton-text w-full" />
        <div className="skeleton-text w-1/2" />
        <div className="skeleton h-6 w-24 rounded-xl" />
        <div className="mt-auto pt-3 space-y-2.5">
          <div className="flex items-center gap-1">
            <div className="skeleton h-8 w-20 rounded-xl" />
            <div className="skeleton h-8 w-20 rounded-xl" />
            <div className="skeleton h-8 w-20 rounded-xl" />
          </div>
          <div className="flex items-center gap-1.5">
            <div className="skeleton flex-1 h-9 rounded-xl" />
            <div className="skeleton h-9 w-9 rounded-xl" />
            <div className="skeleton h-9 w-9 rounded-xl" />
          </div>
        </div>
      </div>
    </article>
  );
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
  compact = false,
}) {
  const link = product.primary_link;
  const formattedPrice = formatPrice(product.latest_observed_price, product.latest_currency || "INR");
  const [showComments, setShowComments] = useState(false);
  const [comments, setComments] = useState([]);
  const [loadingComments, setLoadingComments] = useState(false);
  const [commentText, setCommentText] = useState("");
  const [submittingComment, setSubmittingComment] = useState(false);

  const toggleComments = useCallback(async () => {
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
  }, [showComments, comments.length, product.id]);

  const handleCommentSubmit = useCallback(async (e) => {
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
  }, [commentText, canInteract, product.id, onCommentAdded]);

  const avatarInitial =
    (product.contributor_display_name || product.contributor_username || "U")
      .charAt(0)
      .toUpperCase();

  const isSaved = product.is_saved;
  const isLiked = product.is_liked;
  const likesCount = product.likes_count || 0;
  const commentsCount = product.comments_count || 0;
  const savesCount = product.saves_count || 0;

  return (
    <article className="group flex flex-col overflow-hidden rounded-3xl border border-surface-200 bg-white shadow-sm transition-all duration-300 hover:-translate-y-1 hover:shadow-xl hover:border-brand-200/50">
      {/* Contributor Header */}
      <div className="flex items-center justify-between gap-2 px-4 py-3">
        <Link
          to={`/u/${product.contributor_username}`}
          className="flex min-w-0 items-center gap-2.5 group-hover:text-brand-700 transition-colors"
        >
          {product.contributor_avatar_url ? (
            <img
              src={product.contributor_avatar_url}
              alt={product.contributor_username}
              className="h-8 w-8 shrink-0 rounded-full object-cover ring-2 ring-white"
            />
          ) : (
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-brand-100 font-display text-sm font-bold text-brand-900">
              {avatarInitial}
            </div>
          )}
          <div className="min-w-0">
            <p className="truncate text-sm font-semibold text-surface-900">
              @{product.contributor_username}
            </p>
            <p className="text-[11px] text-surface-400">{formatRelativeDate(product.created_at)}</p>
          </div>
        </Link>

        {link && (
          <span className="inline-flex shrink-0 items-center gap-1 rounded-full border border-surface-200 bg-surface-50 px-2.5 py-1 text-[11px] font-semibold text-surface-700">
            {link.is_suspicious && <AlertTriangle className="h-3 w-3 text-warning-600" aria-hidden="true" />}
            {link.platform}
          </span>
        )}
      </div>

      {/* Product Image */}
      <Link
        to={`/products/${product.id}`}
        className="relative aspect-[4/3] w-full overflow-hidden bg-surface-50"
      >
        <SafeProductImage
          src={product.image_url}
          alt={product.title}
          fallbackLabel={link?.domain || link?.platform || "Community Find"}
          className="h-full w-full object-contain p-2 transition-transform duration-300 group-hover:scale-[1.02]"
        />
        {product.primary_link?.is_suspicious && (
          <span className="absolute right-2 top-2 rounded-full bg-danger-50 px-2 py-0.5 text-[10px] font-semibold text-danger-700 shadow-sm">
            <AlertTriangle className="h-2.5 w-2.5 inline mr-0.5" aria-hidden="true" />
            Suspicious Link
          </span>
        )}
      </Link>

      {/* Card Body */}
      <div className="flex flex-1 flex-col p-4">
        <Link
          to={`/products/${product.id}`}
          className="font-display text-base font-bold leading-snug text-surface-900 line-clamp-2 transition-colors group-hover:text-brand-700"
        >
          {product.title}
        </Link>

        {product.description && (
          <p className="mt-1.5 text-xs leading-relaxed text-surface-600 line-clamp-2">
            {product.description}
          </p>
        )}

        {formattedPrice && (
          <div className="mt-3 rounded-xl border border-success-100 bg-success-50/60 px-3 py-2">
            <div className="flex flex-wrap items-baseline justify-between gap-1">
              <span className="text-base font-bold text-success-800">{formattedPrice}</span>
              <span className="text-[10px] font-medium text-surface-500">
                Community reported — not independently verified
              </span>
            </div>
            {product.latest_location_pin && (
              <p className="mt-1 inline-flex items-center gap-1 text-[11px] font-medium text-success-900">
                <MapPin className="h-3 w-3 shrink-0" aria-hidden="true" />
                <span>Reported near {product.latest_location_pin}</span>
              </p>
            )}
          </div>
        )}

        {/* Social Engagement & Actions */}
        <div className="mt-auto pt-3">
          <div className="flex items-center justify-between gap-1 border-t border-surface-200 pt-3">
            <div className="flex items-center gap-1">
              {onLike && (
                <button
                  onClick={() => onLike(product)}
                  className={`inline-flex h-9 items-center gap-1.5 rounded-xl px-3 text-xs font-medium transition-all duration-150 ${
                    isLiked
                      ? "bg-rose-50 text-rose-600"
                      : "bg-surface-100 text-surface-700 hover:bg-surface-200"
                  }`}
                  title="Like find"
                  aria-label={isLiked ? "Unlike" : "Like"}
                  aria-pressed={isLiked}
                >
                  <Heart className={`h-4 w-4 ${isLiked ? "fill-rose-600" : ""}`} aria-hidden="true" />
                  <span>{likesCount}</span>
                </button>
              )}

              <button
                onClick={toggleComments}
                className="inline-flex h-9 items-center gap-1.5 rounded-xl bg-surface-100 px-3 text-xs font-medium text-surface-700 transition-all hover:bg-surface-200"
                title="Comments"
                aria-label={`Comments (${commentsCount})`}
              >
                <MessageCircle className="h-4 w-4" aria-hidden="true" />
                <span>{commentsCount}</span>
              </button>

              <button
                onClick={() => onSave?.(product.id)}
                className={`inline-flex h-9 items-center gap-1 rounded-xl px-3 text-xs font-medium transition-all duration-150 ${
                  isSaved
                    ? "bg-success-50 text-success-800"
                    : "bg-surface-100 text-surface-700 hover:bg-surface-200"
                }`}
                title="Save product"
                aria-label={isSaved ? "Unsave" : "Save"}
                aria-pressed={isSaved}
              >
                <Bookmark className={`h-4 w-4 ${isSaved ? "fill-success-800" : ""}`} aria-hidden="true" />
                <span>{savesCount}</span>
              </button>
            </div>

            {onReport && (
              <button
                onClick={() => onReport({ type: "product", id: product.id })}
                className="inline-flex h-9 w-9 items-center justify-center rounded-xl text-surface-400 transition-all hover:bg-surface-100 hover:text-danger-600"
                title="Report product"
                aria-label="Report product"
              >
                <Flag className="h-4 w-4" aria-hidden="true" />
              </button>
            )}
          </div>

          <div className="mt-2.5 flex items-center gap-1.5">
            <button
              onClick={() => onAddToCart?.(product.id)}
              className="flex h-9 flex-1 items-center justify-center gap-1.5 whitespace-nowrap rounded-xl bg-brand-700 px-3 text-xs font-semibold text-white transition-all hover:bg-brand-800 active:bg-brand-900 focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2"
            >
              <ShoppingBag className="h-3.5 w-3.5 shrink-0" aria-hidden="true" />
              <span>Add to List</span>
            </button>

            {onAddToCollection && (
              <button
                onClick={() => onAddToCollection(product)}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-surface-200 text-surface-600 transition-all hover:bg-surface-50 hover:text-surface-900"
                title="Add to collection"
                aria-label="Add to collection"
              >
                <FolderPlus className="h-4 w-4" aria-hidden="true" />
              </button>
            )}

            {link && (
              <button
                onClick={() => onOpenSafeLink?.(product.id)}
                className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-surface-200 text-surface-600 transition-all hover:bg-surface-50 hover:text-surface-900"
                title={`Open on ${link.domain}`}
                aria-label={`Open on ${link.domain}`}
              >
                <ExternalLink className="h-4 w-4" aria-hidden="true" />
              </button>
            )}

            <button
              onClick={() => {
                const url = `${window.location.origin}/products/${product.id}`;
                navigator.clipboard?.writeText(url);
              }}
              className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl border border-surface-200 text-surface-600 transition-all hover:bg-surface-50 hover:text-surface-900"
              title="Share product"
              aria-label="Share product"
            >
              <Share2 className="h-4 w-4" aria-hidden="true" />
            </button>
          </div>

          {showComments && (
            <div className="mt-3 space-y-2 rounded-2xl bg-surface-50 p-3 animate-slide-down">
              {loadingComments ? (
                <p className="text-xs text-surface-400">Loading comments...</p>
              ) : comments.length === 0 ? (
                <p className="text-xs text-surface-500">No comments yet. Be the first!</p>
              ) : (
                <div className="max-h-32 space-y-1.5 overflow-y-auto">
                  {comments.map((c) => (
                    <div key={c.id} className="text-xs leading-snug">
                      <span className="font-semibold text-surface-900">@{c.username}</span>{" "}
                      <span className="text-surface-700">{c.content}</span>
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
                  className="min-w-0 flex-1 rounded-lg border border-surface-200 bg-white px-2.5 py-1.5 text-xs focus:border-brand-600 focus:outline-none focus:ring-2 focus:ring-brand-500/20"
                  aria-label="Comment"
                />
                <button
                  type="submit"
                  disabled={submittingComment || !commentText.trim()}
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-lg bg-brand-700 text-white hover:bg-brand-800 disabled:opacity-50 disabled:cursor-not-allowed focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-brand-600 focus-visible:ring-offset-2"
                  aria-label="Send comment"
                >
                  <Send className="h-3 w-3" aria-hidden="true" />
                </button>
              </form>
            </div>
          )}
        </div>
      </div>
    </article>
  );
}

export { ProductCardSkeleton };