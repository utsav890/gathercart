import { useEffect, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { AlertTriangle, CheckCircle2, Link2, ShieldCheck, Upload } from "lucide-react";
import api from "../api/client";
import { useAuth } from "../context/AuthContext";

const PLATFORMS = ["Amazon", "Flipkart", "Zepto", "Blinkit", "Myntra", "Nykaa", "Meesho", "IKEA", "Other"];

export default function ShareProductPage() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const [categories, setCategories] = useState([]);
  const [urlCheck, setUrlCheck] = useState(null);
  const [urlError, setUrlError] = useState("");
  const [form, setForm] = useState({
    url: "",
    title: "",
    brand: "",
    category_slug: "",
    platform: "",
    image_url: "",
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
      setForm((prev) => ({ ...prev, image_url: res.data.url }));
    } catch (err) {
      setError(err.response?.data?.detail || "Image upload failed. You can paste an image URL instead.");
    } finally {
      setUploadingImage(false);
    }
  };

  useEffect(() => {
    api.get("/products/categories").then((res) => setCategories(res.data)).catch(() => {});
  }, []);

  if (!user) {
    return (
      <div className="mx-auto max-w-lg rounded-3xl border border-stone-200 bg-white p-8 text-center shadow-sm">
        <h1 className="font-display text-xl font-bold text-stone-900">Sign in to share products</h1>
        <p className="mt-2 text-sm text-stone-500">
          Create a free account to share product links, report prices, and collaborate with friends.
        </p>
        <div className="mt-5 flex justify-center gap-3">
          <Link
            to="/login"
            className="rounded-xl bg-emerald-800 px-5 py-2.5 text-sm font-semibold text-white hover:bg-emerald-900"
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

  const handleCheckUrl = async () => {
    if (!form.url.trim()) return;
    setUrlError("");
    setUrlCheck(null);
    try {
      const res = await api.get("/products/check-url", { params: { url: form.url.trim() } });
      setUrlCheck(res.data);
      if (res.data.inferred_platform && !form.platform) {
        setForm((prev) => ({ ...prev, platform: res.data.inferred_platform }));
      }
    } catch (err) {
      setUrlError(err.response?.data?.detail || "Invalid product URL.");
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
        observed_price: form.observed_price ? Number(form.observed_price) : null,
        currency: form.currency,
        location_pin: form.location_pin.trim() || null,
        description: form.description.trim() || null,
        tags: form.tags.trim() || null,
        share_to_feed: form.share_to_feed,
        caption: form.caption.trim() || null,
      };
      const res = await api.post("/products", payload);
      navigate(`/products/${res.data.id}`);
    } catch (err) {
      const detail = err.response?.data?.detail;
      setError(typeof detail === "string" ? detail : detail?.message || "Could not submit product.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="mx-auto max-w-2xl">
      <div className="rounded-3xl border border-stone-200 bg-white p-6 shadow-sm sm:p-8">
        <h1 className="font-display text-2xl font-bold text-stone-900">Share a Product Find</h1>
        <p className="mt-1 text-sm text-stone-500">
          Paste a shopping link and add helpful details for friends. Price entry is optional.
        </p>

        <form onSubmit={handleSubmit} className="mt-6 space-y-5">
          {/* Product URL + Safety & Duplicate Check */}
          <div>
            <label className="block text-xs font-semibold text-stone-700">
              Product URL * (https:// or http://)
            </label>
            <div className="mt-1 flex gap-2">
              <div className="relative flex-1">
                <Link2 className="absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-stone-400" />
                <input
                  type="url"
                  required
                  value={form.url}
                  onChange={(e) => setForm({ ...form, url: e.target.value })}
                  onBlur={handleCheckUrl}
                  placeholder="https://www.amazon.in/dp/..."
                  className="w-full rounded-xl border border-stone-200 py-2.5 pl-10 pr-3 text-sm focus:border-emerald-700 focus:outline-none"
                />
              </div>
              <button
                type="button"
                onClick={handleCheckUrl}
                className="rounded-xl border border-stone-200 px-3.5 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-50"
              >
                Verify URL
              </button>
            </div>

            {urlError && (
              <p className="mt-1.5 text-xs text-rose-600">{urlError}</p>
            )}

            {urlCheck && (
              <div className="mt-2 space-y-2">
                {urlCheck.exists && urlCheck.existing_product ? (
                  <div className="flex items-center justify-between rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-900">
                    <div className="flex items-center gap-2">
                      <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />
                      <span>
                        Already shared: <strong>{urlCheck.existing_product.title}</strong>
                      </span>
                    </div>
                    <Link
                      to={`/products/${urlCheck.existing_product.id}`}
                      className="font-semibold text-emerald-800 underline"
                    >
                      View existing
                    </Link>
                  </div>
                ) : (
                  <div className="flex items-center gap-2 rounded-xl border border-emerald-200 bg-emerald-50 p-2.5 text-xs text-emerald-900">
                    {urlCheck.is_suspicious ? (
                      <>
                        <AlertTriangle className="h-4 w-4 text-amber-600" />
                        <span>{urlCheck.warning_reason}</span>
                      </>
                    ) : (
                      <>
                        <ShieldCheck className="h-4 w-4 text-emerald-700" />
                        <span>
                          Valid link on <strong>{urlCheck.domain}</strong>
                          {urlCheck.inferred_platform ? ` (${urlCheck.inferred_platform})` : ""}
                        </span>
                      </>
                    )}
                  </div>
                )}
              </div>
            )}
          </div>

          <div className="grid gap-4 sm:grid-cols-2">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-stone-700">Product Name *</label>
              <input
                type="text"
                required
                value={form.title}
                onChange={(e) => setForm({ ...form, title: e.target.value })}
                placeholder="e.g. Stainless Steel Electric Kettle 1.5L"
                className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-emerald-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-stone-700">Brand</label>
              <input
                type="text"
                value={form.brand}
                onChange={(e) => setForm({ ...form, brand: e.target.value })}
                placeholder="e.g. Pigeon, Sony"
                className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-emerald-700 focus:outline-none"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-stone-700">Shopping Platform</label>
              <select
                value={form.platform}
                onChange={(e) => setForm({ ...form, platform: e.target.value })}
                className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm focus:border-emerald-700 focus:outline-none"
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
              <label className="block text-xs font-semibold text-stone-700">Category</label>
              <select
                value={form.category_slug}
                onChange={(e) => setForm({ ...form, category_slug: e.target.value })}
                className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3.5 py-2.5 text-sm focus:border-emerald-700 focus:outline-none"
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
              <label className="block text-xs font-semibold text-stone-700">
                Product Image URL or Upload (optional)
              </label>
              <div className="mt-1 flex gap-2">
                <input
                  type="url"
                  value={form.image_url}
                  onChange={(e) => setForm({ ...form, image_url: e.target.value })}
                  placeholder="https://... or upload"
                  className="min-w-0 flex-1 rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-emerald-700 focus:outline-none"
                />
                <label className="inline-flex shrink-0 cursor-pointer items-center gap-1.5 rounded-xl border border-stone-200 bg-stone-50 px-3 py-2 text-xs font-semibold text-stone-700 hover:bg-stone-100">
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
          </div>

          {/* Optional Observed Price */}
          <div className="rounded-2xl border border-stone-200 bg-stone-50/70 p-4">
            <div className="flex items-center justify-between">
              <h2 className="text-xs font-bold uppercase tracking-wider text-stone-600">
                Observed Price (Optional)
              </h2>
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
                  onChange={(e) => setForm({ ...form, observed_price: e.target.value })}
                  placeholder="e.g. 799"
                  className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
                />
              </div>
              <div>
                <label className="block text-xs font-medium text-stone-600">Currency</label>
                <select
                  value={form.currency}
                  onChange={(e) => setForm({ ...form, currency: e.target.value })}
                  className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
                >
                  <option value="INR">INR (₹)</option>
                  <option value="USD">USD ($)</option>
                  <option value="EUR">EUR (€)</option>
                </select>
              </div>
              <div>
                <label className="block text-xs font-medium text-stone-600">PIN / Location</label>
                <input
                  type="text"
                  value={form.location_pin}
                  onChange={(e) => setForm({ ...form, location_pin: e.target.value })}
                  placeholder="e.g. 560001"
                  className="mt-1 w-full rounded-xl border border-stone-200 bg-white px-3 py-2 text-sm focus:border-emerald-700 focus:outline-none"
                />
              </div>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-stone-700">
              Why do you recommend it? / Description
            </label>
            <textarea
              rows={3}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="Share what makes this product useful..."
              className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-emerald-700 focus:outline-none"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-stone-700">
              Tags (comma-separated)
            </label>
            <input
              type="text"
              value={form.tags}
              onChange={(e) => setForm({ ...form, tags: e.target.value })}
              placeholder="hostel, budget, kitchen"
              className="mt-1 w-full rounded-xl border border-stone-200 px-3.5 py-2.5 text-sm focus:border-emerald-700 focus:outline-none"
            />
          </div>

          <label className="flex items-center gap-2.5 text-sm text-stone-700">
            <input
              type="checkbox"
              checked={form.share_to_feed}
              onChange={(e) => setForm({ ...form, share_to_feed: e.target.checked })}
              className="h-4 w-4 rounded border-stone-300 text-emerald-800 focus:ring-emerald-700"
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
            className="flex w-full items-center justify-center gap-2 rounded-2xl bg-emerald-800 py-3 text-sm font-semibold text-white shadow-sm transition hover:bg-emerald-900 disabled:opacity-50"
          >
            <CheckCircle2 className="h-4 w-4" />
            <span>{submitting ? "Sharing product..." : "Publish Product Find"}</span>
          </button>
        </form>
      </div>
    </div>
  );
}
