from decimal import Decimal, InvalidOperation
import json
import re
from typing import Any, Dict, List, Optional

from sqlalchemy.orm import Session

from app.services.ai.base_provider import BaseAIProvider
from app.services.ai.nemotron_provider import NemotronProvider
from app.services.ai.shopping_tools import (
    tool_analyze_url,
    tool_compare_product,
    tool_search_community_products,
    tool_search_verified_deals,
)
from app.services.link_intelligence.category_classifier import classify_product_category

URL_RE = re.compile(r"https?://[^\s<>\"']+", re.IGNORECASE)
BUDGET_RE = re.compile(r"(?:under|below|max|upto|less than|<=?)\s*(?:₹|rs\.?|inr|\$)?\s*(\d+(?:,\d+)*(?:\.\d+)?)", re.IGNORECASE)

SYSTEM_INTENT_PROMPT = (
    "You are GatherCart's shopping intent parser. Extract a strict JSON object with keys: "
    "keywords (string or null), brand (string or null), max_budget (number or null), "
    "wants_comparison (boolean), needs_clarification (boolean), clarifying_question (string or null). "
    "Never invent product prices or store listings. Return ONLY valid JSON."
)

SYSTEM_SYNTHESIS_PROMPT = (
    "You are GatherCart AI, a helpful, concise Indian shopping assistant powered by NVIDIA Nemotron. "
    "RULES:\n"
    "1. You MUST ONLY cite products, prices, stores, and savings that appear in the provided VERIFIED_DATA JSON.\n"
    "2. Never invent or guess prices, discounts, stock, or stores.\n"
    "3. Default to Indian retail context: Indian Rupee (₹ / INR) pricing and Indian platforms "
    "(Amazon India, Flipkart, Myntra, Zepto, Blinkit, Swiggy Instamart, BigBasket, Croma, Reliance Digital). "
    "Do NOT reference US retailers (such as Best Buy or Newegg) or USD ($) unless the user explicitly asks.\n"
    "4. Clearly distinguish 'Verified Cheapest Deals' from 'Community-Reported Prices' (unverified).\n"
    "5. Output clean, unescaped Markdown prose without backslash-escaped quotes (write 27\" instead of 27\\\").\n"
    "6. If no matching verified deals or products exist, honestly say so and suggest sharing a link or comparing stores."
)


def sanitize_ai_reply(text: Optional[str]) -> Optional[str]:
    """Unescape stray backslash-escaped quotes from LLM responses."""
    if not text:
        return text
    return text.replace('\\"', '"').replace("\\'", "'").strip()


def _deterministic_parse_intent(message: str) -> Dict[str, Any]:
    url_match = URL_RE.search(message or "")
    budget_match = BUDGET_RE.search(message or "")
    max_budget = None
    if budget_match:
        try:
            max_budget = float(budget_match.group(1).replace(",", ""))
        except ValueError:
            max_budget = None

    cleaned = URL_RE.sub(" ", message or "")
    cleaned = BUDGET_RE.sub(" ", cleaned)
    stop = {
        "hi", "hello", "hey", "find", "me", "a", "an", "the", "best",
        "cheapest", "compare", "deal", "deals", "for", "on", "in",
        "please", "want", "need", "buy", "good", "show", "and", "or", "with",
    }
    tokens = [w for w in re.findall(r"[a-zA-Z0-9]+", cleaned.lower()) if w not in stop]
    keywords = " ".join(tokens[:6]) if tokens else None

    wants_comparison = any(w in (message or "").lower() for w in ("compare", "cheapest", "vs", "versus", "where to buy"))
    needs_clarification = not url_match and not keywords and max_budget is None

    return {
        "url": url_match.group(0) if url_match else None,
        "keywords": keywords,
        "max_budget": max_budget,
        "wants_comparison": wants_comparison,
        "needs_clarification": needs_clarification,
        "clarifying_question": (
            "What kind of product or brand are you looking for, and do you have a target budget?"
            if needs_clarification
            else None
        ),
    }


def run_shopping_assistant(
    db: Session,
    *,
    message: str,
    location: Optional[str] = None,
    history: Optional[List[Dict[str, str]]] = None,
    viewer_id: Optional[str] = None,
    provider: Optional[BaseAIProvider] = None,
) -> Dict[str, Any]:
    """Orchestrate Nemotron reasoning + deterministic Python shopping tools."""
    ai = provider or NemotronProvider()
    intent = _deterministic_parse_intent(message)

    # Use Nemotron for richer NLU when configured and no URL dominates
    if ai.is_configured and not intent["url"]:
        raw_json = ai.chat_completion(
            [
                {"role": "system", "content": SYSTEM_INTENT_PROMPT},
                {"role": "user", "content": message},
            ],
            temperature=0.0,
            max_tokens=200,
        )
        if raw_json:
            try:
                # Extract JSON block if wrapped in markdown
                m = re.search(r"\{.*\}", raw_json, re.DOTALL)
                parsed = json.loads(m.group(0) if m else raw_json)
                if parsed.get("keywords"):
                    intent["keywords"] = str(parsed["keywords"])[:120]
                if parsed.get("max_budget") is not None:
                    intent["max_budget"] = float(parsed["max_budget"])
                if isinstance(parsed.get("wants_comparison"), bool):
                    intent["wants_comparison"] = parsed["wants_comparison"]
                if parsed.get("needs_clarification") and not intent["keywords"]:
                    intent["needs_clarification"] = True
                    intent["clarifying_question"] = parsed.get("clarifying_question")
            except Exception:
                pass

    budget_dec = None
    if intent.get("max_budget") is not None:
        try:
            budget_dec = Decimal(str(intent["max_budget"]))
        except InvalidOperation:
            budget_dec = None

    cat_slug = None
    if intent.get("keywords"):
        cls = classify_product_category(title=intent["keywords"])
        if cls.category_slug != "other" and cls.confidence >= 0.65:
            cat_slug = cls.category_slug

    link_preview = None
    if intent.get("url"):
        link_preview = tool_analyze_url(db, intent["url"], viewer_id=viewer_id)

    deals = tool_search_verified_deals(
        db,
        keywords=intent.get("keywords"),
        max_budget=budget_dec,
        category_slug=None if intent.get("keywords") else cat_slug,
        viewer_id=viewer_id,
    )
    products = tool_search_community_products(
        db,
        keywords=intent.get("keywords"),
        max_budget=budget_dec,
        category_slug=None if intent.get("keywords") else cat_slug,
        viewer_id=viewer_id,
    )

    comparison = None
    if intent.get("wants_comparison"):
        target_pid = (
            (deals[0]["product_id"] if deals else None)
            or (products[0]["id"] if products else None)
        )
        if target_pid:
            comparison = tool_compare_product(db, target_pid, location=location)

    # Grounded synthesis
    grounded_context = {
        "intent": intent,
        "location": location,
        "verified_deals_count": len(deals),
        "verified_deals": [
            {
                "title": d["title"],
                "platform": d["platform"],
                "effective_price": d["effective_price"],
                "competitor_price": d["competitor_price"],
                "savings_amount": d["savings_amount"],
                "savings_percentage": d["savings_percentage"],
            }
            for d in deals
        ],
        "community_products_count": len(products),
        "community_products": [
            {
                "title": p["title"],
                "brand": p.get("brand"),
                "store": (p.get("primary_link") or {}).get("platform"),
                "community_reported_price": float(p["latest_observed_price"])
                if p.get("latest_observed_price") is not None
                else None,
            }
            for p in products
        ],
        "link_preview": {
            "store": (link_preview or {}).get("store", {}).get("store_name"),
            "title": (link_preview or {}).get("detected", {}).get("title"),
            "price": (link_preview or {}).get("detected", {}).get("price"),
        }
        if link_preview and "error" not in link_preview
        else None,
    }

    answer = None
    if ai.is_configured:
        synth_messages = [{"role": "system", "content": SYSTEM_SYNTHESIS_PROMPT}]
        if history:
            for h in history[-4:]:
                if h.get("role") in {"user", "assistant"} and h.get("content"):
                    synth_messages.append({"role": h["role"], "content": h["content"][:500]})
        synth_messages.append(
            {
                "role": "user",
                "content": f"User query: {message}\n\nVERIFIED_DATA:\n{json.dumps(grounded_context, default=str)}",
            }
        )
        answer = sanitize_ai_reply(
            ai.chat_completion(synth_messages, temperature=0.2, max_tokens=450)
        )

    # Deterministic fallback response when Nemotron API key is not configured or unreachable
    if not answer:
        if intent.get("needs_clarification"):
            answer = intent["clarifying_question"]
        elif link_preview and "error" not in link_preview:
            st_name = link_preview["store"]["store_name"]
            det_title = link_preview["detected"].get("title") or "this product"
            answer = f"Analyzed your {st_name} link for **{det_title}**. You can review its details or submit it to compare across stores."
        elif deals:
            top = deals[0]
            answer = (
                f"Found {len(deals)} verified cheapest deal(s). Top match: **{top['title']}** "
                f"on **{top['platform']}** at ₹{top['effective_price']} (saving ₹{top['savings_amount']} / {top['savings_percentage']}% vs checked competitor)."
            )
        elif products:
            answer = f"No verified multi-store cheapest deals matched yet, but I found {len(products)} community-shared product(s) matching your query."
        else:
            answer = "No matching verified deals or community products were found in GatherCart yet. Try pasting a product URL on Share or Compare to add one!"

    return {
        "answer": answer,
        "provider": ai.provider_name if ai.is_configured else "deterministic_tools_fallback",
        "grounded_only": True,
        "intent": intent,
        "clarifying_question": intent.get("clarifying_question"),
        "deals": deals,
        "products": products,
        "comparison": comparison,
        "link_preview": link_preview,
    }
