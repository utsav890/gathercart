import { useEffect, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { Copy, ExternalLink, Scale, Share2 } from "lucide-react";
import api from "../api/client";
import { formatPrice } from "../components/ProductCard";

export default function SharedDealPage() {
  const { shareSlug } = useParams();
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [copied, setCopied] = useState(false);

  useEffect(() => {
    api
      .get(`/share/${shareSlug}`)
      .then((res) => setData(res.data))
      .catch(() => setData(null))
      .finally(() => setLoading(false));
  }, [shareSlug]);

  if (loading) return <div className="h-60 animate-pulse rounded-3xl bg-stone-200/70" />;
  if (!data) {
    return (
      <div className="rounded-3xl border border-stone-200 bg-white p-8 text-center">
        <p className="font-display text-lg font-bold text-stone-800">Shared deal not found</p>
      </div>
    );
  }

  const shareUrl = window.location.href;
  const whatsappUrl = `https://wa.me/?text=${encodeURIComponent(`${data.product.title} on GatherCart: ${shareUrl}`)}`;

  return (
    <div className="mx-auto max-w-2xl space-y-6">
      <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm">
        <span className="rounded-full bg-[#E8EFE9] px-3 py-1 text-xs font-semibold text-[#075B46]">
          Shared GatherCart Deal
        </span>
        <h1 className="mt-3 font-display text-2xl font-bold text-[#252821]">
          {data.product.title}
        </h1>
        {data.savings_percentage && (
          <p className="mt-1 text-sm font-bold text-[#075B46]">
            Verified Savings: {Number(data.savings_percentage).toFixed(0)}% ({formatPrice(data.savings_amount)})
          </p>
        )}

        <div className="mt-4 flex flex-wrap gap-2">
          <a
            href={whatsappUrl}
            target="_blank"
            rel="noopener noreferrer"
            className="inline-flex items-center gap-1.5 rounded-xl bg-[#075B46] px-4 py-2 text-xs font-semibold text-white hover:bg-[#064837]"
          >
            <Share2 className="h-3.5 w-3.5" />
            <span>Share on WhatsApp</span>
          </a>
          <button
            onClick={() => {
              navigator.clipboard?.writeText(shareUrl);
              setCopied(true);
              setTimeout(() => setCopied(false), 2000);
            }}
            className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 px-4 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
          >
            <Copy className="h-3.5 w-3.5" />
            <span>{copied ? "Copied!" : "Copy Link"}</span>
          </button>
          <Link
            to={`/products/${data.product.id}/compare`}
            className="inline-flex items-center gap-1.5 rounded-xl border border-stone-200 px-4 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
          >
            <Scale className="h-3.5 w-3.5" />
            <span>Full Comparison</span>
          </Link>
        </div>
      </div>

      {data.comparison?.verified_listings?.length > 0 && (
        <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm space-y-3">
          <h2 className="font-display text-base font-bold text-[#252821]">
            Verified Store Prices
          </h2>
          {data.comparison.verified_listings.map((lst) => (
            <div
              key={lst.listing_id}
              className="flex items-center justify-between rounded-xl border border-stone-100 bg-[#F8F6F0] px-4 py-3 text-sm"
            >
              <span className="font-semibold">{lst.platform}</span>
              <div className="flex items-center gap-3">
                <span className="font-bold text-[#075B46]">
                  {formatPrice(lst.effective_price, lst.currency)}
                </span>
                <a
                  href={lst.original_url}
                  target="_blank"
                  rel="noopener noreferrer"
                  className="text-[#075B46] hover:underline"
                >
                  <ExternalLink className="h-4 w-4" />
                </a>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
