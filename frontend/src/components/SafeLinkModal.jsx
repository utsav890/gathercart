import { AlertTriangle, ExternalLink, ShieldCheck, X } from "lucide-react";

export default function SafeLinkModal({ linkInfo, onClose }) {
  if (!linkInfo) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-surface-900/50 p-4 backdrop-blur-sm animate-fade-in">
      <div className="w-full max-w-md rounded-3xl border border-surface-200 bg-white p-6 shadow-2xl animate-scale-in">
        <div className="flex items-start justify-between gap-3">
          <div className="flex items-center gap-2.5">
            <div
              className={`flex h-10 w-10 items-center justify-center rounded-xl ${
                linkInfo.is_suspicious
                  ? "bg-warning-100 text-warning-700"
                  : "bg-success-50 text-success-800"
              }`}
            >
              {linkInfo.is_suspicious ? (
                <AlertTriangle className="h-5 w-5" aria-hidden="true" />
              ) : (
                <ShieldCheck className="h-5 w-5" aria-hidden="true" />
              )}
            </div>
            <div>
              <h3 className="font-display text-base font-bold text-surface-900">
                Leaving GatherCart
              </h3>
              <p className="text-xs text-surface-500">
                Destination store: {linkInfo.platform || linkInfo.domain}
              </p>
            </div>
          </div>
          <button
            onClick={onClose}
            className="rounded-lg p-1 text-surface-400 transition-colors hover:bg-surface-100 hover:text-surface-700"
            aria-label="Close"
          >
            <X className="h-5 w-5" aria-hidden="true" />
          </button>
        </div>

        <div className="mt-4 rounded-xl border border-surface-200 bg-surface-50 p-3">
          <p className="text-[11px] font-medium uppercase tracking-wider text-surface-500">
            Destination Domain
          </p>
          <p className="mt-0.5 break-all text-sm font-semibold text-surface-900">
            {linkInfo.domain}
          </p>
          <p className="mt-1 break-all text-xs text-surface-500 line-clamp-2">{linkInfo.url}</p>
        </div>

        {linkInfo.is_suspicious && (
          <div className="mt-3 rounded-xl border border-warning-200 bg-warning-50 p-3 text-xs text-warning-900">
            <p className="font-semibold">Safety Notice</p>
            <p className="mt-0.5">{linkInfo.warning_reason}</p>
          </div>
        )}

        <p className="mt-3 text-xs text-surface-500">
          Purchases and checkout happen directly on the external website. GatherCart is not affiliated with this store.
        </p>

        <div className="mt-5 flex items-center justify-end gap-2.5">
          <button
            onClick={onClose}
            className="rounded-xl border border-surface-200 px-4 py-2 text-sm font-medium text-surface-700 transition-colors hover:bg-surface-50"
          >
            Cancel
          </button>
          <a
            href={linkInfo.url}
            target="_blank"
            rel="noopener noreferrer"
            onClick={onClose}
            className="flex items-center gap-1.5 rounded-xl bg-brand-700 px-4 py-2 text-sm font-semibold text-white transition-colors hover:bg-brand-800"
          >
            <span>Open {linkInfo.domain}</span>
            <ExternalLink className="h-4 w-4" aria-hidden="true" />
          </a>
        </div>
      </div>
    </div>
  );
}