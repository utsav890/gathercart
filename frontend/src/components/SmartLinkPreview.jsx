import { AlertTriangle, CheckCircle2, Clock, HelpCircle, Loader2, Sparkles, Tag } from "lucide-react";
import { formatPrice } from "./ProductCard";

const STATUS_STYLES = {
  auto_detected: {
    label: "Auto-detected",
    cls: "bg-[#E8EFE9] text-[#075B46] border-[#075B46]/20",
  },
  user_entered: {
    label: "User entered",
    cls: "bg-[#D6B878]/20 text-[#252821] border-[#D6B878]/50",
  },
  needs_review: {
    label: "Needs review",
    cls: "bg-amber-50 text-amber-800 border-amber-200",
  },
  unavailable: {
    label: "Not available",
    cls: "bg-stone-100 text-stone-500 border-stone-200",
  },
};

export function FieldStatusBadge({ status }) {
  const cfg = STATUS_STYLES[status] || STATUS_STYLES.unavailable;
  return (
    <span
      className={`inline-flex items-center rounded-full border px-2 py-0.5 text-[10px] font-semibold ${cfg.cls}`}
    >
      {cfg.label}
    </span>
  );
}

export function ExtractionProgressSteps({ analyzing, preview }) {
  if (!analyzing && !preview) return null;

  const steps = [
    {
      key: "store",
      label: "Detecting store",
      done: Boolean(preview?.store?.store_name),
    },
    {
      key: "info",
      label: "Finding product information",
      done: Boolean(preview?.detected?.title),
    },
    {
      key: "image",
      label: "Detecting image",
      done: Boolean(preview?.detected?.image_url),
    },
    {
      key: "category",
      label: "Identifying category",
      done: Boolean(preview?.detected?.category_slug && preview.detected.category_slug !== "other"),
    },
    {
      key: "price",
      label: "Checking available price metadata",
      done: preview?.detected?.price !== null && preview?.detected?.price !== undefined,
    },
  ];

  return (
    <div className="rounded-2xl border border-[#D6B878]/40 bg-[#F8F6F0] p-4">
      <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#075B46]">
        {analyzing ? (
          <Loader2 className="h-3.5 w-3.5 animate-spin" />
        ) : (
          <Sparkles className="h-3.5 w-3.5" />
        )}
        <span>
          {analyzing ? "Analyzing product link..." : "Link Intelligence Summary"}
        </span>
      </div>

      <div className="mt-3 grid grid-cols-1 gap-2 sm:grid-cols-2 lg:grid-cols-3">
        {steps.map((s) => (
          <div
            key={s.key}
            className="flex items-center gap-2 rounded-xl border border-stone-200/80 bg-white px-3 py-2 text-xs"
          >
            {analyzing ? (
              <Loader2 className="h-3.5 w-3.5 shrink-0 animate-spin text-[#075B46]" />
            ) : s.done ? (
              <CheckCircle2 className="h-3.5 w-3.5 shrink-0 text-[#075B46]" />
            ) : (
              <HelpCircle className="h-3.5 w-3.5 shrink-0 text-stone-400" />
            )}
            <span className={s.done ? "font-medium text-[#252821]" : "text-stone-500"}>
              {s.label}
            </span>
          </div>
        ))}
      </div>

      {preview?.extraction?.failure_reason && (
        <div className="mt-3 flex items-start gap-2 rounded-xl border border-[#D6B878]/60 bg-white px-3 py-2.5 text-xs text-[#252821]">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
          <div>
            <p className="font-semibold">Manual completion ready</p>
            <p className="text-stone-600">{preview.extraction.failure_reason}</p>
          </div>
        </div>
      )}
    </div>
  );
}

export default function SmartLinkPreview({ preview, form, analyzing = false }) {
  if (analyzing) {
    return (
      <div className="overflow-hidden rounded-3xl border border-[#D6B878]/50 bg-white p-5 shadow-sm">
        <div className="grid animate-pulse gap-4 sm:grid-cols-12">
          <div className="aspect-[4/3] rounded-2xl bg-stone-200/80 sm:col-span-4" />
          <div className="space-y-3 sm:col-span-8">
            <div className="h-5 w-24 rounded-full bg-stone-200" />
            <div className="h-6 w-3/4 rounded-xl bg-stone-200" />
            <div className="h-4 w-1/3 rounded-xl bg-stone-200" />
            <div className="h-12 w-full rounded-xl bg-stone-100" />
          </div>
        </div>
      </div>
    );
  }
  if (!preview && !form.title) return null;

  const displayTitle = form.title || preview?.detected?.title || "Untitled Product";
  const displayBrand = form.brand || preview?.detected?.brand;
  const displayImage = form.image_url || preview?.detected?.image_url;
  const displayPrice = form.observed_price || preview?.detected?.price;
  const displayCurrency = form.currency || preview?.detected?.currency || "INR";
  const storeName = preview?.store?.store_name || form.platform || "Store";

  return (
    <div className="overflow-hidden rounded-3xl border border-[#D6B878]/50 bg-white shadow-sm">
      <div className="border-b border-stone-100 bg-[#E8EFE9]/60 px-5 py-3">
        <div className="flex flex-wrap items-center justify-between gap-2">
          <span className="text-xs font-bold uppercase tracking-wider text-[#075B46]">
            Live Product Preview
          </span>
          {preview?.extraction?.checked_at && (
            <span className="inline-flex items-center gap-1 text-[11px] text-stone-500">
              <Clock className="h-3 w-3" />
              Checked {new Date(preview.extraction.checked_at).toLocaleTimeString()}
            </span>
          )}
        </div>
      </div>

      <div className="grid gap-4 p-5 sm:grid-cols-12">
        <div className="aspect-[4/3] overflow-hidden rounded-2xl bg-[#F8F6F0] sm:col-span-4">
          {displayImage ? (
            <img src={displayImage} alt={displayTitle} className="h-full w-full object-cover" />
          ) : (
            <div className="flex h-full w-full flex-col items-center justify-center text-[#075B46]/40">
              <Tag className="h-8 w-8" />
              <span className="mt-1 text-[11px] text-stone-500">No preview image</span>
            </div>
          )}
        </div>

        <div className="flex flex-col justify-between sm:col-span-8">
          <div>
            <div className="flex flex-wrap items-center gap-2">
              <span className="rounded-full bg-[#075B46] px-2.5 py-0.5 text-[11px] font-semibold text-white">
                {storeName}
              </span>
              {form.variant && (
                <span className="rounded-full bg-[#F8F6F0] px-2.5 py-0.5 text-[11px] font-medium text-[#252821]">
                  {form.variant}
                </span>
              )}
              {form.pack_size && (
                <span className="rounded-full bg-[#F8F6F0] px-2.5 py-0.5 text-[11px] font-medium text-[#252821]">
                  {form.pack_size}
                </span>
              )}
              {preview?.detected?.availability && (
                <span className="rounded-full bg-[#E8EFE9] px-2.5 py-0.5 text-[11px] font-semibold text-[#075B46]">
                  {preview.detected.availability}
                </span>
              )}
            </div>

            <h3 className="mt-2 font-display text-lg font-bold text-[#252821] line-clamp-2">
              {displayTitle}
            </h3>
            {displayBrand && (
              <p className="text-xs font-medium text-stone-500">{displayBrand}</p>
            )}
          </div>

          {displayPrice ? (
            <div className="mt-3 rounded-xl border border-[#075B46]/15 bg-[#E8EFE9]/50 px-3 py-2">
              <p className="text-base font-bold text-[#075B46]">
                {formatPrice(displayPrice, displayCurrency)}
              </p>
              <p className="text-[11px] text-stone-600">
                {form.observed_price
                  ? "Community reported — not independently verified."
                  : preview?.detected?.price_disclaimer}
              </p>
            </div>
          ) : (
            <p className="mt-3 text-xs text-stone-500">
              Price unavailable — you can enter an observed price manually below.
            </p>
          )}
        </div>
      </div>
    </div>
  );
}
