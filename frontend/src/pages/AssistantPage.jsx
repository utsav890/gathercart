import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { BadgeCheck, Bot, ExternalLink, Scale, Send, Sparkles } from "lucide-react";
import api from "../api/client";
import { formatPrice } from "../components/ProductCard";
import { useUserLocation } from "../hooks/useUserLocation";
import { useToast } from "../context/ToastContext";

const QUICK_PROMPTS = [
  "Find cheapest kettle under ₹1500",
  "Compare Amul butter across Blinkit and Zepto",
  "Show verified electronics deals",
];

export default function AssistantPage() {
  const { location } = useUserLocation();
  const { success: showToast, error: showError, warning: showWarning } = useToast();
  const [aiStatus, setAiStatus] = useState(null);
  const [messages, setMessages] = useState([
    {
      role: "assistant",
      content:
        "Hi! I'm GatherCart AI. Ask me to find products under a budget, compare prices across stores, or paste any shopping link for instant analysis.",
      deals: [],
      products: [],
      comparison: null,
      link_preview: null,
    },
  ]);
  const [input, setInput] = useState("");
  const [sending, setSending] = useState(false);

  useEffect(() => {
    api.get("/ai/status").then((res) => setAiStatus(res.data)).catch(() => {});
  }, []);

  const sendMessage = async (textOverride) => {
    const text = (textOverride ?? input).trim();
    if (!text || sending) return;

    const nextMessages = [...messages, { role: "user", content: text }];
    setMessages(nextMessages);
    if (!textOverride) setInput("");
    setSending(true);

    try {
      const history = nextMessages.slice(-6).map((m) => ({ role: m.role, content: m.content }));
      const res = await api.post("/ai/chat", {
        message: text,
        location: location.pin || location.city || null,
        history,
      });
      const d = res.data;
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: d.answer,
          deals: d.deals || [],
          products: d.products || [],
          comparison: d.comparison || null,
          link_preview: d.link_preview || null,
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          role: "assistant",
          content: "Sorry, I couldn't reach the shopping intelligence service right now.",
        },
      ]);
      showError("AI service unavailable.");
    } finally {
      setSending(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl space-y-5">
      {/* Header */}
      <section className="rounded-3xl border border-surface-200 bg-white p-5 shadow-sm sm:p-6">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <span className="inline-flex items-center gap-1.5 rounded-full bg-brand-50 px-3 py-1 text-xs font-semibold text-brand-700">
              <Bot className="h-3.5 w-3.5" aria-hidden="true" /> GatherCart AI Assistant
            </span>
            <h1 className="mt-2 font-display text-2xl font-bold text-surface-900">
              Ask Nemotron Shopping Intelligence
            </h1>
            <p className="mt-1 text-xs text-surface-500">
              AI orchestrates GatherCart's verified deals & comparison tools — prices are never fabricated by AI.
            </p>
          </div>

          {aiStatus && (
            <span className="rounded-full border border-warning-200 bg-warning-50 px-3 py-1 text-[11px] font-semibold text-warning-800">
              {aiStatus.nemotron_configured ? "NVIDIA Nemotron Active" : "Deterministic Tools Mode"}
            </span>
          )}
        </div>

        {/* Quick Prompts */}
        <div className="mt-4 flex flex-wrap gap-2">
          {QUICK_PROMPTS.map((qp) => (
            <button
              key={qp}
              type="button"
              onClick={() => sendMessage(qp)}
              className="rounded-full border border-surface-200 bg-surface-50 px-3 py-1.5 text-xs font-medium text-surface-700 transition-all hover:border-brand-700 hover:text-brand-700"
            >
              {qp}
            </button>
          ))}
        </div>
      </section>

      {/* Conversation Thread */}
      <section className="space-y-4 rounded-3xl border border-surface-200 bg-white p-5 shadow-sm">
        <div className="max-h-[55vh] space-y-4 overflow-y-auto pr-1">
          {messages.map((msg, idx) => (
            <div
              key={idx}
              className={`flex flex-col ${msg.role === "user" ? "items-end" : "items-start"}`}
            >
              <div
                className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed ${
                  msg.role === "user"
                    ? "bg-brand-700 text-white"
                    : "border border-surface-200 bg-surface-50 text-surface-900"
                }`}
              >
                {msg.content}
              </div>

              {/* Grounded Verified Deals */}
              {msg.deals?.length > 0 && (
                <div className="mt-2 grid w-full gap-2.5 sm:grid-cols-2">
                  {msg.deals.map((d) => (
                    <div
                      key={d.deal_id}
                      className="rounded-2xl border border-brand-200 bg-brand-50/50 p-3 text-xs"
                    >
                      <div className="flex items-center justify-between gap-2">
                        <span className="inline-flex items-center gap-1 font-bold text-brand-700">
                          <BadgeCheck className="h-3.5 w-3.5" aria-hidden="true" /> {d.platform}
                        </span>
                        <span className="rounded-full bg-brand-700 px-2 py-0.5 text-[10px] font-bold text-white">
                          Save {Number(d.savings_percentage).toFixed(0)}%
                        </span>
                      </div>
                      <p className="mt-1 font-semibold text-surface-900 line-clamp-1">{d.title}</p>
                      <p className="mt-1 text-sm font-bold text-brand-700">
                        {formatPrice(d.effective_price)}{" "}
                        <span className="text-xs font-normal text-surface-500 line-through">
                          {formatPrice(d.competitor_price)}
                        </span>
                      </p>
                      <div className="mt-2 flex gap-2">
                        <Link
                          to={`/products/${d.product_id}/compare`}
                          className="inline-flex items-center gap-1 font-semibold text-brand-700 hover:underline"
                        >
                          <Scale className="h-3 w-3" aria-hidden="true" /> Compare
                        </Link>
                        <a
                          href={d.cheapest_url}
                          target="_blank"
                          rel="noopener noreferrer"
                          className="inline-flex items-center gap-1 font-semibold text-surface-700 hover:underline"
                        >
                          Store <ExternalLink className="h-3 w-3" aria-hidden="true" />
                        </a>
                      </div>
                    </div>
                  ))}
                </div>
              )}

              {/* Grounded Community Products */}
              {msg.products?.length > 0 && msg.deals?.length === 0 && (
                <div className="mt-2 grid w-full gap-2.5 sm:grid-cols-2">
                  {msg.products.slice(0, 4).map((p) => (
                    <Link
                      key={p.id}
                      to={`/products/${p.id}`}
                      className="rounded-2xl border border-surface-200 bg-white p-3 text-xs transition-colors hover:border-brand-700"
                    >
                      <p className="font-semibold text-surface-900 line-clamp-1">{p.title}</p>
                      <p className="mt-0.5 text-surface-500">
                        {p.primary_link?.platform || "Store"}
                        {p.latest_observed_price
                          ? ` · ${formatPrice(p.latest_observed_price, p.latest_currency)} (Community reported)`
                          : ""}
                      </p>
                    </Link>
                  ))}
                </div>
              )}

              {/* Link Preview Result */}
              {msg.link_preview && !msg.link_preview.error && (
                <div className="mt-2 w-full rounded-2xl border border-warning-200 bg-white p-3 text-xs">
                  <span className="font-bold text-brand-700">
                    {msg.link_preview.store?.store_name}
                  </span>
                  <p className="mt-0.5 font-semibold text-surface-900">
                    {msg.link_preview.detected?.title || "Link ready for manual completion"}
                  </p>
                  <Link to="/share" className="mt-1 inline-block font-semibold text-brand-700 underline">
                    Open in Share Product →
                  </Link>
                </div>
              )}
            </div>
          ))}

          {sending && (
            <div className="inline-flex items-center gap-2 rounded-2xl border border-surface-200 bg-surface-50 px-4 py-2.5 text-xs text-surface-600">
              <Sparkles className="h-3.5 w-3.5 animate-spin text-brand-700" aria-hidden="true" />
              <span>Checking verified deals & stores...</span>
            </div>
          )}
        </div>

        {/* Input Form */}
        <form
          onSubmit={(e) => {
            e.preventDefault();
            sendMessage();
          }}
          className="flex gap-2 border-t border-surface-100 pt-4"
        >
          <input
            type="text"
            value={input}
            onChange={(e) => setInput(e.target.value)}
            placeholder="Ask for a product, budget, comparison, or paste a shopping URL..."
            className="min-w-0 flex-1 rounded-2xl border border-surface-200 bg-surface-50/60 px-4 py-2.5 text-sm focus:border-brand-600 focus:bg-white focus:outline-none focus:ring-2 focus:ring-brand-500/20"
          />
          <button
            type="submit"
            disabled={sending || !input.trim()}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-2xl bg-brand-700 px-4 py-2.5 text-sm font-semibold text-white transition-colors hover:bg-brand-800 disabled:opacity-50"
          >
            <Send className="h-4 w-4" aria-hidden="true" />
            <span className="hidden sm:inline">Ask AI</span>
          </button>
        </form>
      </section>
    </div>
  );
}