from datetime import datetime, timezone
from decimal import Decimal
import json
import re
from typing import Any, Dict, List, Optional

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.models.deals import PriceObservation, ProductListing, SearchSession, VerifiedDeal
from app.models.product import Product, ProductLink
from app.services.ai.base_provider import BaseAIProvider
from app.services.ai.nemotron_agent import URL_RE, _deterministic_parse_intent, sanitize_ai_reply
from app.services.ai.nemotron_provider import NemotronProvider
from app.services.discovery.adapters import PLATFORM_ADAPTERS
from app.services.discovery.discovery_engine import get_product_comparison
from app.services.link_intelligence.category_classifier import classify_product_category
from app.services.link_intelligence.link_preview_service import generate_link_preview
from app.services.product_matching.product_matcher import match_products
from app.services.url_resolver.product_resolver import resolve_product_url

QUANTITY_RE = re.compile(
    r"\b(\d+(?:\.\d+)?\s*(?:kg|g|gm|gms|grams|ml|l|ltr|litre|litres|pack|pcs|pc|units?|tablets?|capsules?))\b",
    re.IGNORECASE,
)

SEARCH_NLU_PROMPT = (
    "You are GatherCart's AI product search parser. Extract a strict JSON object from the user's shopping query with keys: "
    "product_name (string), brand (string or null), quantity (string or null), variant (string or null), "
    "category (string or null), max_budget (number or null), keywords (string). "
    "Never invent prices, URLs, or store listings. Return ONLY valid JSON."
)

FOLLOWUP_SYSTEM_PROMPT = (
    "You are GatherCart AI explaining or refining a multi-platform Indian shopping search. "
    "RULES: Only cite prices (in ₹ / INR unless specified), Indian stores (Amazon India, Flipkart, Myntra, "
    "Zepto, Blinkit, Swiggy Instamart, BigBasket, Croma, Reliance Digital), fees, and products present in the "
    "VERIFIED_SEARCH_DATA JSON. Never reference US retailers (Best Buy, Newegg) or USD ($). "
    "Never fabricate prices, availability, or savings. Output clean unescaped prose without backslash-escaped "
    "quotes (write 27\" instead of 27\\\"). Keep your answer concise (2-4 sentences)."
)


def _json_default(obj: Any) -> Any:
    if isinstance(obj, Decimal):
        return float(obj)
    if isinstance(obj, datetime):
        return obj.isoformat()
    return str(obj)


def _dumps(data: Any) -> str:
    return json.dumps(data, default=_json_default)


def _loads(raw: Optional[str], default: Any) -> Any:
    if not raw:
        return default
    try:
        return json.loads(raw)
    except Exception:
        return default


def _extract_quantity(text: str) -> Optional[str]:
    m = QUANTITY_RE.search(text or "")
    return m.group(1).strip() if m else None


def _normalize_query(query: str) -> str:
    return " ".join(re.findall(r"[a-zA-Z0-9]+", (query or "").lower()))


def _build_stage(key: str, label: str, status: str, detail: Optional[str] = None) -> Dict[str, Any]:
    return {"key": key, "label": label, "status": status, "detail": detail}


def _find_matching_products(
    db: Session,
    *,
    keywords: Optional[str],
    brand: Optional[str],
    quantity: Optional[str],
    url: Optional[str] = None,
    canonical_url: Optional[str] = None,
) -> List[Product]:
    if url or canonical_url:
        listing_matches = db.scalars(
            select(Product)
            .join(ProductListing, ProductListing.product_id == Product.id)
            .where(
                Product.is_removed.is_(False),
                or_(
                    ProductListing.original_url == url,
                    ProductListing.canonical_url == (canonical_url or url),
                ),
            )
            .limit(5)
        ).all()
        if listing_matches:
            return list(listing_matches)
        product_url_matches = db.scalars(
            select(Product)
            .join(ProductLink, ProductLink.product_id == Product.id)
            .where(
                Product.is_removed.is_(False),
                or_(
                    ProductLink.url == url,
                    ProductLink.canonical_url == (canonical_url or url),
                ),
            )
            .limit(5)
        ).all()
        if product_url_matches:
            return list(product_url_matches)

    tokens = [t for t in re.findall(r"[a-zA-Z0-9]+", (keywords or "").lower()) if len(t) >= 2]
    stmt = select(Product).where(Product.is_removed.is_(False))
    if tokens:
        conditions = []
        for tok in tokens[:5]:
            like = f"%{tok}%"
            conditions.append(Product.title.ilike(like))
            conditions.append(Product.brand.ilike(like))
            conditions.append(Product.description.ilike(like))
        stmt = stmt.where(or_(*conditions))
    elif brand:
        stmt = stmt.where(Product.brand.ilike(f"%{brand}%"))

    candidates = list(db.scalars(stmt.order_by(desc(Product.created_at)).limit(30)).all())
    if not candidates:
        return []

    target = {
        "title": keywords or brand or "",
        "brand": brand,
        "pack_size": quantity,
        "variant": None,
    }
    scored: List[tuple[int, Product]] = []
    for prod in candidates:
        res = match_products(
            target,
            {
                "title": prod.title,
                "brand": prod.brand,
                "pack_size": prod.pack_size,
                "variant": prod.variant,
            },
        )
        scored.append((res.get("match_score", 0), prod))
    scored.sort(key=lambda item: item[0], reverse=True)
    return [prod for _, prod in scored]


def _serialize_listing(entry: Dict[str, Any], product: Product, is_exact: bool = True) -> Dict[str, Any]:
    price = float(entry["price"]) if entry.get("price") is not None else None
    mrp = float(entry["mrp"]) if entry.get("mrp") is not None else None
    effective = float(entry["effective_price"]) if entry.get("effective_price") is not None else price
    delivery_fee = float(entry["delivery_fee"]) if entry.get("delivery_fee") is not None else None
    handling_fee = float(entry["handling_fee"]) if entry.get("handling_fee") is not None else None
    discount_pct = None
    if mrp and price and mrp > price:
        discount_pct = round(((mrp - price) / mrp) * 100, 1)

    obs_at = entry.get("observed_at")
    return {
        "listing_id": entry.get("listing_id"),
        "observation_id": entry.get("observation_id"),
        "product_id": product.id,
        "product_name": product.title,
        "brand": product.brand,
        "quantity": product.pack_size,
        "variant": product.variant,
        "image_url": product.image_url,
        "platform": entry.get("platform"),
        "platform_id": entry.get("platform_id"),
        "parent_platform": entry.get("parent_platform"),
        "service_type": entry.get("service_type"),
        "price": price,
        "mrp": mrp,
        "discount_percentage": discount_pct,
        "delivery_fee": delivery_fee,
        "handling_fee": handling_fee,
        "effective_price": effective,
        "currency": entry.get("currency", "INR"),
        "availability": entry.get("availability", "unknown"),
        "verification_status": entry.get("verification_status", "pending"),
        "is_fresh": bool(entry.get("is_fresh", False)),
        "is_exact_match": is_exact,
        "location": entry.get("location"),
        "observed_at": obs_at.isoformat() if isinstance(obs_at, datetime) else obs_at,
        "original_url": entry.get("original_url"),
    }


def _compute_lowest_verified_price(verified_cards: List[Dict[str, Any]]) -> Optional[Dict[str, Any]]:
    eligible = [
        c
        for c in verified_cards
        if c.get("is_exact_match")
        and c.get("is_fresh")
        and c.get("availability") != "out_of_stock"
        and c.get("effective_price") is not None
        and c.get("verification_status") in {"verified", "community_confirmed"}
    ]
    if len(eligible) < 2:
        return None

    eligible.sort(key=lambda x: x["effective_price"])
    winner = eligible[0]
    runner_up = eligible[1]
    savings_amount = round(runner_up["effective_price"] - winner["effective_price"], 2)
    if savings_amount <= 0:
        return None
    savings_pct = (
        round((savings_amount / runner_up["effective_price"]) * 100, 1)
        if runner_up["effective_price"] > 0
        else None
    )
    checked_count = len({c["platform"] for c in eligible if c.get("platform")})
    return {
        "platform": winner["platform"],
        "platform_id": winner.get("platform_id"),
        "product_name": winner["product_name"],
        "image_url": winner.get("image_url"),
        "effective_price": winner["effective_price"],
        "currency": winner.get("currency", "INR"),
        "runner_up_platform": runner_up["platform"],
        "runner_up_price": runner_up["effective_price"],
        "savings_amount": savings_amount,
        "savings_percentage": savings_pct,
        "checked_platforms_count": checked_count,
        "original_url": winner.get("original_url"),
        "observed_at": winner.get("observed_at"),
        "label": f"Lowest verified price among {checked_count} checked platforms.",
    }


def execute_ai_search(
    db: Session,
    *,
    query: str,
    location: Optional[str] = None,
    user_id: Optional[str] = None,
    force_url: bool = False,
    provider: Optional[BaseAIProvider] = None,
) -> Dict[str, Any]:
    """Run the 7-stage AI-orchestrated multi-platform search and persist a SearchSession."""
    clean_query = (query or "").strip()
    is_url = force_url or bool(URL_RE.match(clean_query))
    query_type = "url" if is_url else "natural_language"
    stages: List[Dict[str, Any]] = []
    ai = provider or NemotronProvider()

    session = SearchSession(
        user_id=user_id,
        raw_query=clean_query[:1024],
        normalized_query=_normalize_query(clean_query)[:512] or clean_query[:512],
        query_type=query_type,
        location=location,
        status="running",
        current_stage="understanding_search",
        stages_json=_dumps(stages),
    )
    db.add(session)
    db.flush()

    # Stage 1: Understanding your search
    identified: Dict[str, Any] = {
        "product_name": None,
        "brand": None,
        "quantity": _extract_quantity(clean_query),
        "variant": None,
        "category": None,
        "max_budget": None,
        "keywords": None,
        "url": clean_query if is_url else None,
        "platform": None,
        "image_url": None,
        "ai_used": False,
    }

    if is_url:
        try:
            resolved = resolve_product_url(clean_query)
            preview = generate_link_preview(db, raw_url=clean_query, allow_network_fetch=False)
            detected = preview.get("detected", {})
            store = preview.get("store", {})
            identified.update(
                {
                    "product_name": detected.get("title") or resolved.get("slug_title"),
                    "brand": detected.get("brand"),
                    "quantity": detected.get("pack_size") or identified["quantity"],
                    "variant": detected.get("variant"),
                    "category": detected.get("category_name"),
                    "keywords": detected.get("title") or resolved.get("slug_title"),
                    "url": preview.get("canonical_url") or resolved.get("canonical_url") or clean_query,
                    "platform": store.get("store_name") or resolved.get("platform"),
                    "image_url": detected.get("image_url"),
                    "extracted_price": detected.get("price"),
                    "currency": detected.get("currency") or "INR",
                }
            )
            stages.append(_build_stage("understanding_search", "Understanding your search", "completed", "Parsed product URL"))
        except Exception as exc:
            stages.append(_build_stage("understanding_search", "Understanding your search", "failed", str(exc)))
    else:
        det = _deterministic_parse_intent(clean_query)
        identified["keywords"] = det.get("keywords") or clean_query
        identified["max_budget"] = det.get("max_budget")
        identified["product_name"] = det.get("keywords") or clean_query
        if ai.is_configured:
            try:
                raw_json = ai.chat_completion(
                    [
                        {"role": "system", "content": SEARCH_NLU_PROMPT},
                        {"role": "user", "content": clean_query},
                    ],
                    temperature=0.0,
                    max_tokens=220,
                )
                if raw_json:
                    m = re.search(r"\{.*\}", raw_json, re.DOTALL)
                    parsed = json.loads(m.group(0) if m else raw_json)
                    identified["product_name"] = parsed.get("product_name") or identified["product_name"]
                    identified["brand"] = parsed.get("brand") or identified["brand"]
                    identified["quantity"] = parsed.get("quantity") or identified["quantity"]
                    identified["variant"] = parsed.get("variant") or identified["variant"]
                    identified["category"] = parsed.get("category") or identified["category"]
                    if parsed.get("max_budget") is not None:
                        identified["max_budget"] = float(parsed["max_budget"])
                    identified["keywords"] = parsed.get("keywords") or identified["keywords"]
                    identified["ai_used"] = True
            except Exception:
                pass
        if not identified.get("category") and identified.get("product_name"):
            cls_res = classify_product_category(title=identified["product_name"])
            identified["category"] = cls_res.category_name
        stages.append(
            _build_stage(
                "understanding_search",
                "Understanding your search",
                "completed",
                "Nemotron NLU" if identified["ai_used"] else "Deterministic parser",
            )
        )

    # Stage 2: Identifying the product
    matched_products = _find_matching_products(
        db,
        keywords=identified.get("keywords") or identified.get("product_name"),
        brand=identified.get("brand"),
        quantity=identified.get("quantity"),
        url=clean_query if is_url else None,
        canonical_url=identified.get("url") if is_url else None,
    )
    primary_product = matched_products[0] if matched_products else None
    if primary_product:
        identified["product_id"] = primary_product.id
        identified["product_name"] = primary_product.title
        identified["brand"] = identified["brand"] or primary_product.brand
        identified["quantity"] = identified["quantity"] or primary_product.pack_size
        identified["variant"] = identified["variant"] or primary_product.variant
        identified["image_url"] = identified["image_url"] or primary_product.image_url
    stages.append(
        _build_stage(
            "identifying_product",
            "Identifying the product",
            "completed",
            primary_product.title if primary_product else (identified.get("product_name") or "No catalog match yet"),
        )
    )

    # Stage 3: Searching available platforms
    verified_cards: List[Dict[str, Any]] = []
    pending_cards: List[Dict[str, Any]] = []
    alternatives: List[Dict[str, Any]] = []
    checked_platforms: List[str] = []

    if primary_product:
        comparison = get_product_comparison(db, primary_product, location=location)
        for item in comparison.get("verified_listings", []):
            verified_cards.append(_serialize_listing(item, primary_product, is_exact=True))
        for item in comparison.get("other_listings", []):
            pending_cards.append(_serialize_listing(item, primary_product, is_exact=True))
        checked_platforms = sorted({c["platform"] for c in (verified_cards + pending_cards) if c.get("platform")})

        # Map alternatives from other products
        for alt in comparison.get("alternative_products", []):
            alt_prod = db.get(Product, alt["product_id"])
            if not alt_prod:
                continue
            alt_deal = db.scalar(
                select(VerifiedDeal).where(
                    VerifiedDeal.product_id == alt_prod.id,
                    VerifiedDeal.status == "verified",
                )
            )
            alt_listing = db.scalar(
                select(ProductListing).where(ProductListing.product_id == alt_prod.id)
            )
            alternatives.append(
                {
                    "product_id": alt_prod.id,
                    "product_name": alt_prod.title,
                    "brand": alt_prod.brand,
                    "quantity": alt_prod.pack_size,
                    "image_url": alt_prod.image_url,
                    "match_score": alt.get("match_score"),
                    "reason": "Different brand or pack size — not an identical match",
                    "effective_price": float(alt_deal.effective_price) if alt_deal else None,
                    "currency": "INR",
                    "platform": alt_listing.platform if alt_listing else None,
                    "original_url": alt_listing.original_url if alt_listing else None,
                    "is_verified": bool(alt_deal),
                }
            )
    # Also include related non-identical matched products as alternatives if none were flagged by strict matcher
    if not alternatives and len(matched_products) > 1:
        seen_ids = {primary_product.id} if primary_product else set()
        for alt_prod in matched_products[1:6]:
            if alt_prod.id in seen_ids:
                continue
            seen_ids.add(alt_prod.id)
            alt_deal = db.scalar(
                select(VerifiedDeal).where(
                    VerifiedDeal.product_id == alt_prod.id,
                    VerifiedDeal.status == "verified",
                )
            )
            alt_listing = db.scalar(
                select(ProductListing).where(ProductListing.product_id == alt_prod.id)
            )
            alternatives.append(
                {
                    "product_id": alt_prod.id,
                    "product_name": alt_prod.title,
                    "brand": alt_prod.brand,
                    "quantity": alt_prod.pack_size,
                    "image_url": alt_prod.image_url,
                    "match_score": None,
                    "reason": "Different brand or pack size — not an identical match",
                    "effective_price": (
                        float(alt_deal.effective_price)
                        if alt_deal
                        else (float(alt_prod.extracted_price) if alt_prod.extracted_price else None)
                    ),
                    "currency": alt_prod.extracted_currency or "INR",
                    "platform": alt_listing.platform if alt_listing else None,
                    "original_url": alt_listing.original_url if alt_listing else None,
                    "is_verified": bool(alt_deal),
                }
            )

    # Filter by budget if specified
    max_budget = identified.get("max_budget")
    if max_budget is not None:
        verified_cards = [
            c for c in verified_cards if c.get("effective_price") is None or c["effective_price"] <= max_budget
        ]

    stages.append(
        _build_stage(
            "searching_platforms",
            "Searching available platforms",
            "completed",
            f"Checked {len(checked_platforms)} platforms with real listings",
        )
    )

    # Stage 4: Matching equivalent products
    stages.append(
        _build_stage(
            "matching_products",
            "Matching equivalent products",
            "completed",
            f"{len(verified_cards) + len(pending_cards)} exact listings, {len(alternatives)} alternatives",
        )
    )

    # Stage 5: Verifying prices
    stages.append(
        _build_stage(
            "verifying_prices",
            "Verifying prices",
            "completed",
            f"{len(verified_cards)} verified fresh, {len(pending_cards)} unverified/stale",
        )
    )

    # Stage 6: Comparing final prices
    verified_cards.sort(key=lambda c: c.get("effective_price") if c.get("effective_price") is not None else float("inf"))
    lowest_verified = _compute_lowest_verified_price(verified_cards)
    stages.append(
        _build_stage(
            "comparing_prices",
            "Comparing final prices",
            "completed",
            lowest_verified["label"] if lowest_verified else "Need >= 2 fresh verified listings to confirm lowest price",
        )
    )

    # Build platform coverage for all 10 adapters (honest status for unchecked platforms)
    search_term = identified.get("product_name") or identified.get("keywords") or clean_query
    covered_ids = {
        (c.get("platform_id") or "").lower() for c in (verified_cards + pending_cards)
    }
    covered_names = {
        (c.get("platform") or "").lower() for c in (verified_cards + pending_cards)
    }
    unchecked_platforms: List[Dict[str, Any]] = []
    for pid, adapter in PLATFORM_ADAPTERS.items():
        if pid in covered_ids or adapter.display_name.lower() in covered_names:
            continue
        unchecked_platforms.append(
            {
                "platform_id": pid,
                "platform": adapter.display_name,
                "parent_platform": adapter.parent_platform,
                "service_type": adapter.service_type,
                "status": "not_checked",
                "reason": "No verified listing in catalog — search directly on platform",
                "search_url": adapter.build_search_url(search_term),
            }
        )

    # Stage 7: Preparing results
    last_verified_at = datetime.now(timezone.utc).isoformat()
    stages.append(_build_stage("preparing_results", "Preparing results", "completed", "Ready"))

    results_payload: Dict[str, Any] = {
        "search_id": session.id,
        "query": clean_query,
        "query_type": query_type,
        "location": location,
        "status": "completed",
        "last_verified_at": last_verified_at,
        "identified_product": identified,
        "checked_platforms_count": len(checked_platforms),
        "checked_platforms": checked_platforms,
        "lowest_verified_price": lowest_verified,
        "verified_listings": verified_cards,
        "pending_listings": pending_cards,
        "alternatives": alternatives,
        "unchecked_platforms": unchecked_platforms,
    }

    session.identified_product_json = _dumps(identified)
    session.status = "completed"
    session.current_stage = "preparing_results"
    session.stages_json = _dumps(stages)
    session.results_json = _dumps(results_payload)
    db.commit()
    db.refresh(session)

    return {
        **results_payload,
        "stages": stages,
    }


def get_search_status(db: Session, search_id: str) -> Optional[Dict[str, Any]]:
    session = db.get(SearchSession, search_id)
    if not session:
        return None
    return {
        "search_id": session.id,
        "status": session.status,
        "current_stage": session.current_stage,
        "stages": _loads(session.stages_json, []),
        "updated_at": session.updated_at.isoformat() if session.updated_at else None,
    }


def get_search_results(db: Session, search_id: str) -> Optional[Dict[str, Any]]:
    session = db.get(SearchSession, search_id)
    if not session:
        return None
    results = _loads(session.results_json, {})
    return {
        **results,
        "search_id": session.id,
        "status": session.status,
        "stages": _loads(session.stages_json, []),
    }


def follow_up_search(
    db: Session,
    *,
    search_id: str,
    message: str,
    provider: Optional[BaseAIProvider] = None,
) -> Optional[Dict[str, Any]]:
    session = db.get(SearchSession, search_id)
    if not session:
        return None

    results = _loads(session.results_json, {})
    verified = list(results.get("verified_listings", []))
    pending = list(results.get("pending_listings", []))
    alternatives = list(results.get("alternatives", []))
    msg_lower = (message or "").lower()
    applied_filters: Dict[str, Any] = {}

    # Platform filter detection (e.g. "Show only Blinkit and Zepto")
    matched_platforms = [
        adapter.display_name
        for pid, adapter in PLATFORM_ADAPTERS.items()
        if adapter.display_name.lower() in msg_lower or pid.replace("_", " ") in msg_lower
    ]
    if matched_platforms:
        allowed = {p.lower() for p in matched_platforms}
        verified = [c for c in verified if (c.get("platform") or "").lower() in allowed]
        pending = [c for c in pending if (c.get("platform") or "").lower() in allowed]
        applied_filters["platforms"] = matched_platforms

    # Budget filter detection (e.g. "under ₹500")
    det = _deterministic_parse_intent(message)
    if det.get("max_budget") is not None:
        cap = det["max_budget"]
        verified = [c for c in verified if c.get("effective_price") is None or c["effective_price"] <= cap]
        pending = [c for c in pending if c.get("effective_price") is None or c["effective_price"] <= cap]
        applied_filters["max_budget"] = cap

    lowest_verified = _compute_lowest_verified_price(verified)
    updated_results = {
        **results,
        "verified_listings": verified,
        "pending_listings": pending,
        "alternatives": alternatives,
        "lowest_verified_price": lowest_verified,
    }

    # Build grounded reply
    ai = provider or NemotronProvider()
    reply: Optional[str] = None
    if ai.is_configured:
        summary_data = {
            "query": results.get("query"),
            "lowest_verified_price": lowest_verified,
            "verified_listings": verified[:6],
            "alternatives_count": len(alternatives),
            "applied_filters": applied_filters,
        }
        reply = sanitize_ai_reply(
            ai.chat_completion(
                [
                    {"role": "system", "content": FOLLOWUP_SYSTEM_PROMPT},
                    {"role": "user", "content": f"Question: {message}\n\nVERIFIED_SEARCH_DATA:\n{_dumps(summary_data)}"},
                ],
                temperature=0.2,
                max_tokens=220,
            )
        )

    if not reply:
        if lowest_verified:
            reply = (
                f"{lowest_verified['platform']} has the lowest verified effective price at "
                f"{lowest_verified['currency']} {lowest_verified['effective_price']:.2f} "
                f"(saving {lowest_verified['currency']} {lowest_verified['savings_amount']:.2f} vs "
                f"{lowest_verified['runner_up_platform']})."
            )
        elif verified:
            top = verified[0]
            reply = (
                f"Found {len(verified)} verified listing(s) matching your criteria — "
                f"{top['platform']} at {top.get('currency', 'INR')} {top.get('effective_price')}."
            )
        else:
            reply = "No verified listings matched that filter. Try broadening your platform or budget filter."

    return {
        "search_id": search_id,
        "reply": reply,
        "applied_filters": applied_filters,
        "results": updated_results,
    }
