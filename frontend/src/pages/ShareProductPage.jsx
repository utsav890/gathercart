import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Link2, MapPin, Sparkles, Upload } from "lucide-react";
import api from "../api/client";
import SmartLinkPreview, {
  ExtractionProgressSteps,
  FieldStatusBadge,
} from "../components/SmartLinkPreview";
import { useAuth } from "../context/AuthContext";
import { useUserLocation } from "../hooks/useUserLocation";

const PLATFORMS = [
  "Amazon",
  "Amazon Now",
  "Flipkart",
  "Flipkart Minutes",
  "Myntra",
  "Zepto",
  "Blinkit",
  "Swiggy Instamart",
  "BigBasket",
  "BigBasket Now",
  "Ajio",
  "Meesho",
  "Nykaa",
  "Croma",
  "Reliance Digital",
  "IKEA",
  "Other Store",
];

function normalizePlatformOption(storeName) {
  if (!storeName) return "";
  const low = storeName.trim().toLowerCase();
  if (low === "amazon india" || low === "amazon.in" || low === "amazon.com" || low === "amazon") {
    return "Amazon";
  }
  const exact = PLATFORMS.find((p) => p.toLowerCase() === low);
  return exact || "Other Store";
}

const SAMPLE_URL = "https://www.zepto.com/pn/nirmal-3-in-1-wet-dhoop-zipper/pvid/2cd45207";

export default function ShareProductPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const { location: savedLoc, detecting: detectingLoc, locationError, detectLocation } = useUserLocation();
  const [categories, setCategories] = useState([]);
  const [preview, setPreview] = useState(null);
  const [analyzing, setAnalyzing] = useState(false);
  const [urlError, setUrlError] = useState("");
  const [fieldStatuses, setFieldStatuses] = useState({});
  const [form, setForm] = useState({
    url: "",
    title: "",
    brand: "",
    category_slug: "",
    platform: "",
    image_url: "",
    variant: "",
    pack_size: "",
    observed_price: "",
    currency: "INR",
    location_pin: "",
    description: "",
    tags: "",
    share_to_feed: true,
    caption: "",
  });
  const [submitting, setSubmitting] = useState(false);
  const [uploadingImage, setUploadingImage] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    api.get("/products/categories").then((res) => setCategories(res.data)).catch(() => {});
  }, []);

  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-sm">
        <h1 className="font-display text-xl font-bold text-[#252821]">Sign in to share products</h1>
        <p className="mt-2 text-sm text-stone-500">
          Create a free account to analyze product links, report prices, and share finds with friends.
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <Link
            to="/login"
            className="rounded-xl bg-[#075B46] px-5 py-2.5 text-sm font-semibold text-white hover:bg-[#064837]"
          >
            Sign in
          </Link>
          <Link
            to="/register"
            className="rounded-xl border border-stone-200 px-5 py-2.5 text-sm font-semibold text-stone-700 hover:bg-stone-50"
          >
            Register
          </Link>
        </div>
      </div>
    );
  }

  const updateField = (key, value) => {
    setForm((prev) => ({ ...prev, [key]: value }));
    setFieldStatuses((prev) => ({
      ...prev,
      [key]: value ? "user_entered" : "unavailable",
    }));
  };

  const handleAnalyzeUrl = async (overrideUrl) => {
    const raw = (typeof overrideUrl === "string" ? overrideUrl : form.url).trim();
    if (!raw) return;

    // Immediately reset stale detection & form state before request
    setAnalyzing(true);
    setPreview(null);
    setUrlError("");
    setError("");
    setFieldStatuses({});
    setForm((prev) => ({
      ...prev,
      url: raw,
      title: "",
      brand: "",
      category_slug: "",
      platform: "",
      image_url: "",
      variant: "",
      pack_size: "",
      observed_price: "",
      description: "",
      tags: "",
    }));

    try {
      const res = await api.post("/link-preview", { url: raw });
      const data = res.data;
      setPreview(data);
      setFieldStatuses(data.field_statuses || {});

      const det = data.detected || {};
      setForm((prev) => ({
        ...prev,
        title: det.title || "",
        brand: det.brand || "",
        description: det.description || "",
        image_url: det.image_url || "",
        category_slug: det.category_slug || "",
        platform: normalizePlatformOption(data.store?.store_name),
        variant: det.variant || "",
        pack_size: det.pack_size || "",
        tags: det.tags || "",
        observed_price: det.price ? String(det.price) : "",
        currency: det.currency || prev.currency,
      }));
    } catch (err) {
      setPreview(null);
      setUrlError(err.response?.data?.detail || "Could not validate or analyze this URL.");
    } finally {
      setAnalyzing(false);
    }
  };

  const handleImageUpload = async (e) => {
    const file = e.target.files?.[0];
    if (!file) return;
    setUploadingImage(true);
    setError("");
    try {
      const fd = new FormData();
      fd.append("file", file);
      const res = await api.post("/media/upload?visibility=public", fd, {
        headers: { "Content-Type": "multipart/form-data" },
      });
      updateField("image_url", res.data.url);
    } catch (err) {
      setError(err.response?.data?.detail || "Image upload failed. You can paste an image URL instead.");
    } finally {
      setUploadingImage(false);
    }
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError("");
    setSubmitting(true);
    try {
      const payload = {
        url: form.url.trim(),
        title: form.title.trim(),
        brand: form.brand.trim() || null,
        category_slug: form.category_slug || null,
        platform: form.platform || null,
        image_url: form.image_url.trim() || null,
        variant: form.variant.trim() || null,
        pack_size: form.pack_size.trim() || null,
        sku: preview?.detected?.sku || null,
        gtin: preview?.detected?.gtin || null,
        extracted_price: preview?.detected?.price || null,
        extracted_currency: preview?.detected?.currency || null,
        price_type: preview?.detected?.price_type || null,
        extraction_source: preview?.extraction?.source || null,
        extraction_status: preview?.extraction?.status || null,
        classification_method: preview?.detected?.classification_method || null,
        classification_confidence: preview?.detected?.classification_confidence || null,
        observed_price: form.observed_price ? Number(form.observed_price) : null,
        currency: form.currency,
        location_pin: form.location_pin.trim() || savedLoc.pin || savedLoc.city || null,
        description: form.description.trim() || null,
        tags: form.tags.trim() || null,
        share_to_feed: form.share_to_feed,
        caption: form.caption.trim() || null,
      };
      const res = await api.post("/products", payload);
      navigate(`/products/${res.data.id}`);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === "string" ? detail : detail?.message || "Could not publish product.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-3xl space-y-6">
      <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm sm:p-8">
        <div className="flex items-center gap-2 text-xs font-bold uppercase tracking-wider text-[#075B46]">
          <Sparkles className="h-4 w-4" />
          <span>Smart Product Link Intelligence</span>
        </div>
        <h1 className="mt-1 font-display text-2xl font-bold text-[#252821]">
          Share a Product Find
        </h1>
        <p className="mt-1 text-sm text-stone-500">
          Paste any shopping link to auto-detect store, title, image, category, and permitted price metadata. Review or edit any field before publishing.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          {/* URL Input */}
          <div>
            <label className="block text-xs font-semibold text-[#252821]">
              Product URL * (https:// or http://)
            </label>
            <div className="mt-1 flex flex-col gap-2 sm:flex-row">
              <div className="relative flex-1">
                <Link2 className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
                <input
                  type="url"
                  required
                  value={form.url}
                  onChange={(e) => {
                    setForm({ ...form, url: e.target.value });
                    if (preview) setPreview(null);
                  }}
                  onBlur={() => form.url.trim() && !preview && handleAnalyzeUrl()}
                  placeholder="https://..."
                  className="w-full rounded-xl border border-stone-200 py-2.5 pl-10 pr-3 text-sm focus:border-[#075B46] focus:outline-none"
                />
              </div>
              <button
                type="button"
                disabled={analyzing || !form.url.trim()}
                onClick={() => handleAnalyzeUrl()}
                className="inline-flex shrink-0 items-center justify-center gap-1.5 rounded-xl bg-[#075B46] px-4 py-2.5 text-xs font-semibold text-white transition hover:bg-[#064837] disabled:opacity-50"
              >
                <Sparkles className="h-3.5 w-3.5" />
                <span>{analyzing ? "Detecting..." : "Detect Details"}</span>
              </button>
            </div>
            <div className="mt-2 flex flex-wrap items-center gap-2 text-xs text-stone-500">
              <span>Example:</span>
              <button
                type="button"
                onClick={() => handleAnalyzeUrl(SAMPLE_URL)}
                className="rounded-full border border-stone-200 bg-[#F8F6F0] px-3 py-1 text-[11px] font-medium text-[#075B46] hover:border-[#075B46]"
              >
                Try sample link (Zepto)
              </button>
            </div>
            {urlError && <p className="mt-1.5 text-xs text-rose-600">{urlError}</p>}
          </div>

          {/* Progressive Detection Status */}
          <ExtractionProgressSteps analyzing={analyzing} preview={preview} />

          {/* Duplicate Detection Banner */}
          {preview?.duplicate?.exists && preview.duplicate.existing_product && (
            <div className="flex flex-col justify-between gap-3 rounded-2xl border border-amber-300 bg-amber-50 p-4 text-xs text-amber-950 sm:flex-row sm:items-center">
              <div className="flex items-start gap-2.5">
                <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-amber-600" />
                <div>
                  <p className="font-bold">
                    Similar product already shared ({preview.duplicate.match_type})
                  </p>
                  <p className="mt-0.5 text-amber-900">
                    "{preview.duplicate.existing_product.title}" — Consider adding a price report or comment on the existing entry instead of creating a duplicate.
                  </p>
                </div>
              </div>
              <Link
                to={`/products/${preview.duplicate.existing_product.id}`}
                className="shrink-0 rounded-xl bg-amber-800 px-3.5 py-2 text-center font-semibold text-white hover:bg-amber-900"
              >
                View Existing
              </Link>
            </div>
          )}

          {/* Live Preview Card */}
          <SmartLinkPreview preview={preview} form={form} analyzing={analyzing} />

          {/* Editable Product Fields */}
          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#252821]">Product Name *</label>
                {fieldStatuses.title && <FieldStatusBadge status={fieldStatuses.title} />}
              </div>
              <input
                type="text"
                required
                value={form.title}
                onChange={(e) => updateField("title", e.target.value)}
                placeholder="e.g. Stainless Steel Electric Kettle 1.5L"
                className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
              />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#252821]">Brand</label>
                {fieldStatuses.brand && <FieldStatusBadge status={fieldStatuses.brand} />}
              </div>
              <input
                type="text"
                value={form.brand}
                onChange={(e) => updateField("brand", e.target.value)}
                placeholder="e.g. Pigeon, Sony"
                className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
              />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#252821]">Store / Platform</label>
                {fieldStatuses.store && <FieldStatusBadge status={fieldStatuses.store} />}
              </div>
              <select
                value={form.platform}
                onChange={(e) => updateField("platform", e.target.value)}
                className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
              >
                <option value="">Auto-detect or select</option>
                {PLATFORMS.map((pl) => (
                  <option key={pl} value={pl}>
                    {pl}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#252821]">Category</label>
                {fieldStatuses.category && <FieldStatusBadge status={fieldStatuses.category} />}
              </div>
              <select
                value={form.category_slug}
                onChange={(e) => updateField("category_slug", e.target.value)}
                className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
              >
                <option value="">Select category</option>
                {categories.map((c) => (
                  <option key={c.id} value={c.slug}>
                    {c.name}
                  </option>
                ))}
              </select>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#252821]">
                  Image URL or Upload
                </label>
                {fieldStatuses.image_url && <FieldStatusBadge status={fieldStatuses.image_url} />}
              </div>
              <div className="mt-1 flex gap-2">
                <input
                  type="url"
                  value={form.image_url}
                  onChange={(e) => updateField("image_url", e.target.value)}
                  placeholder="https://... or upload"
                  className="min-w-0 flex-1 rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
                />
                <label className="inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-xl border border-stone-200 bg-[#F8F6F0] px-3 py-2 text-xs font-semibold text-[#252821] hover:bg-stone-100">
                  <Upload className="h-3.5 w-3.5" />
                  <span>{uploadingImage ? "Uploading..." : "Upload"}</span>
                  <input
                    type="file"
                    accept="image/jpeg,image/png,image/webp,image/gif"
                    onChange={handleImageUpload}
                    disabled={uploadingImage}
                    className="hidden"
                  />
                </label>
              </div>
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#252821]">Variant (optional)</label>
                {fieldStatuses.variant && <FieldStatusBadge status={fieldStatuses.variant} />}
              </div>
              <input
                type="text"
                value={form.variant}
                onChange={(e) => updateField("variant", e.target.value)}
                placeholder="e.g. Matte Black, 256GB"
                className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
              />
            </div>

            <div>
              <div className="flex items-center justify-between">
                <label className="text-xs font-semibold text-[#252821]">Pack Size (optional)</label>
                {fieldStatuses.pack_size && <FieldStatusBadge status={fieldStatuses.pack_size} />}
              </div>
              <input
                type="text"
                value={form.pack_size}
                onChange={(e) => updateField("pack_size", e.target.value)}
                placeholder="e.g. 500 ml, Pack of 2"
                className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
              />
            </div>
          </div>

          {/* Price Section */}
          <div className="rounded-2xl border border-stone-200 bg-[#F8F6F0] p-4">
            <div className="flex flex-wrap items-center justify-between gap-2">
              <div className="flex items-center gap-2">
                <h2 className="text-xs font-bold uppercase tracking-wider text-[#252821]">
                  Observed Price (Optional)
                </h2>
                {fieldStatuses.price && <FieldStatusBadge status={fieldStatuses.price} />}
              </div>
              <span className="text-[11px] text-stone-500">
                Community reported — not independently verified.
              </span>
            </div>
            <div className="mt-3 grid gap-3 sm:grid-cols-3">
              <div>
                <label className="block text-xs font-medium text-stone-600">Price</label>
                <input
                  type="number"
                  min="0.01"
                  step="0.01"
                  value={form.observed_price}
                  onChange={(e) => updateField("observed_price", e.target.value)}
                  placeholder="e.g. 799"
                  className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm focus:border-[#075B46] focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-stone-600">Currency</label>
                <select
                  value={form.currency}
                  onChange={(e) => setForm({ ...form, currency: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm focus:border-[#075B46] focus:outline-none"
                >
                  <option value="INR">INR (₹)</option>
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                  <option value="GBP">GBP (£)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-stone-600">PIN / Location</label>
                <div className="mt-1 flex gap-1.5">
                  <input
                    type="text"
                    value={form.location_pin || savedLoc.pin || ""}
                    onChange={(e) => setForm({ ...form, location_pin: e.target.value })}
                    placeholder="e.g. 560001"
                    className="min-w-0 flex-1 rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm focus:border-[#075B46] focus:outline-none"
                  />
                  <button
                    type="button"
                    disabled={detectingLoc}
                    onClick={async () => {
                      const detected = await detectLocation();
                      if (detected) {
                        setForm((prev) => ({
                          ...prev,
                          location_pin: detected.pin || detected.city || "",
                        }));
                      }
                    }}
                    className="inline-flex shrink-0 items-center gap-1 rounded-xl border border-stone-200 bg-white px-2.5 py-2 text-xs font-semibold text-[#075B46] hover:bg-[#E8EFE9]"
                    title="Detect current PIN / area"
                  >
                    <MapPin className="h-3.5 w-3.5" />
                    <span>{detectingLoc ? "..." : "Detect"}</span>
                  </button>
                </div>
                {locationError && (
                  <p className="mt-1 text-[11px] text-amber-700">{locationError}</p>
                )}
              </div>
            </div>
          </div>

          <div>
            <div className="flex items-center justify-between">
              <label className="text-xs font-semibold text-[#252821]">
                Description / Recommendation
              </label>
              {fieldStatuses.description && <FieldStatusBadge status={fieldStatuses.description} />}
            </div>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => updateField("description", e.target.value)}
              placeholder="Share what makes this product useful..."
              className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-[#252821]">
              Tags (comma-separated)
            </label>
            <input
              type="text"
              value={form.tags}
              onChange={(e) => setForm({ ...form, tags: e.target.value })}
              placeholder="hostel, budget, kitchen"
              className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-[#075B46] focus:outline-none"
            />
          </div>

          <label className="flex items-center gap-2.5 text-sm text-[#252821]">
            <input
              type="checkbox"
              checked={form.share_to_feed}
              onChange={(e) => setForm({ ...form, share_to_feed: e.target.checked })}
              className="h-4 w-4 rounded border-stone-300 text-[#075B46] focus:ring-[#075B46]"
            />
            <span>Also post this find to the community feed</span>
          </label>

          {error && (
            <div className="rounded-xl border border-rose-200 bg-rose-50 px-4 py-3 text-xs text-rose-700">
              {error}
            </div>
          )}

          <button
            type="submit"
            disabled={submitting}
            className="flex w-full items-center justify-center gap-2 rounded-2xl bg-[#075B46] py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-[#064837] disabled:opacity-50"
          >
            <CheckCircle2 className="h-4 w-4" />
            <span>{submitting ? "Publishing..." : "Publish Product"}</span>
          </button>
        </form>
      </div>
    </div>
  );
}
