import { AlertTriangle, ExternalLink, ShieldCheck, X } from "lucide-react";

export default function SafeLinkModal({ linkInfo, onClose }) {
  if (!linkInfo) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-stone-900/50 p-4 backdrop-blur-sm">
      <div className="w-full max-w-md rounded-2xl border border-stone-200 bg-white p-6 shadow-xl">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                linkInfo.is_suspicious
                  ? "bg-amber-100 text-amber-700"
                  : "bg-emerald-50 text-emerald-800"
              }`}
            >
              {linkInfo.is_suspicious ? (
                <AlertTriangle className="h-5 w-5" />
              ) : (
                <ShieldCheck className="h-5 w-5" />
              )}
            </div>
            <div>
              <h3 className="font-display text-base font-bold text-stone-900">
                Leaving GatherCart
              </h3>
              <p className="text-xs text-stone-500">
                Destination store: {linkInfo.platform || linkInfo.domain}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-stone-400 hover:bg-stone-100 hover:text-stone-700"
            aria-label="Close"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="mt-4 rounded-xl border border-stone-200 bg-stone-50 p-3">
          <p className="text-[11px] font-medium uppercase tracking-wider text-stone-500">
            Destination Domain
          </p>
          <p className="mt-0.5 break-all text-sm font-semibold text-stone-900">
            {linkInfo.domain}
          </p>
          <p className="mt-1 break-all text-xs text-stone-500 line-clamp-2">{linkInfo.url}</p>
        </div>

        {linkInfo.is_suspicious && (
          <div className="mt-3 rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
            <p className="font-semibold">Safety Notice</p>
            <p className="mt-0.5">{linkInfo.warning_reason}</p>
          </div>
        )}

        <p className="mt-3 text-xs text-stone-500">
          Purchases and checkout happen directly on the external website. GatherCart is not affiliated with this store.
        </p>

        <div className="mt-5 flex items-center justify-end gap-2.5">
          <button
            onClick={onClose}
            className="rounded-xl border border-stone-200 px-4 py-2 text-sm font-medium text-stone-700 hover:bg-stone-50"
          >
            Cancel
          </button>
          <a
            href={linkInfo.url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={onClose}
            className="flex items-center gap-1.5 rounded-xl bg-emerald-800 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-900"
          >
            <span>Open {linkInfo.domain}</span>
            <ExternalLink className="h-4 w-4" />
          </a>
        </div>
      </div>
    </div>
  );
}
