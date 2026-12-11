from datetime import datetime, timezone
from decimal import Decimal
import asyncio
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
from app.services.discovery.adapters.base_adapter import validate_delivery_location, _generate_quantity_variants
from app.services.discovery.web_search import get_web_search_router
from app.services.discovery.web_search.query_planner import QueryPlanner
from app.services.discovery.web_search.deduplication import get_platform_for_url
from app.services.discovery.discovery_engine import get_product_comparison
from app.services.discovery.search_query_builder import build_deduplicated_search_query
from app.services.product_matching.attribute_matcher import extract_normalized_quantity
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

    # Normalize quantity for better matching
    norm_qty = extract_normalized_quantity(quantity) if quantity else None
    norm_qty_str = f"{norm_qty.value:g}{norm_qty.unit}" if norm_qty else None
    
    # Generate quantity variants for broader matching
    qty_variants = _generate_quantity_variants(quantity) if norm_qty else []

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
    
    # Also search by quantity variants in pack_size
    if qty_variants:
        qty_conditions = []
        for var in qty_variants[:5]:
            qty_conditions.append(Product.pack_size.ilike(f"%{var}%"))
        if qty_conditions:
            stmt = stmt.where(or_(*qty_conditions))

    candidates = list(db.scalars(stmt.order_by(desc(Product.created_at)).limit(30)).all())
    if not candidates:
        return []

    target = {
        "title": keywords or brand or "",
        "brand": brand,
        "pack_size": norm_qty_str or quantity,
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


async def _stage_web_discovery(
    db: Session,
    *,
    identified: Dict[str, Any],
    location: Optional[str],
    search_session_id: str,
    stages: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Stage 2.5: Discover product URLs on the open web.
    Returns discovered_products[] with verification_status="discovered".
    """
    try:
        query_planner = QueryPlanner()
        platforms = [
            {"platform_id": pid, "display_name": a.display_name, "service_type": a.service_type}
            for pid, a in PLATFORM_ADAPTERS.items()
        ]

        plan = await query_planner.generate_queries(
            product_name=identified.get("product_name") or identified.get("keywords") or "",
            brand=identified.get("brand"),
            quantity=identified.get("quantity"),
            platforms=platforms,
            nemotron_provider=NemotronProvider() if NemotronProvider().is_configured else None,
        )

        router = get_web_search_router()
        from app.services.discovery.web_search.deduplication import get_all_allowed_domains
        allowed_domains = get_all_allowed_domains()

        raw_results = await router.search(
            queries=plan.queries,
            domains=allowed_domains,
        )

        # Filter and deduplicate to product page URLs
        from app.services.discovery.web_search.deduplication import filter_product_urls, deduplicate_urls
        product_urls = filter_product_urls([r.url for r in raw_results], allowed_domains)
        product_urls = deduplicate_urls(product_urls)

        # Prepare discovered URL data for batch extraction
        discovered_url_data = []
        for url in product_urls:
            platform_id = get_platform_for_url(url)
            # Find which queries/providers contributed to this URL
            source_providers = []
            source_query_ids = []
            for r in raw_results:
                if r.url == url:
                    source_providers.append(r.provider)
            discovered_url_data.append(
                {
                    "canonical_url": url,
                    "original_urls": [url],
                    "source_providers": source_providers or ["unknown"],
                    "source_query_ids": source_query_ids,
                }
            )

        # Persist discovered URLs to DB
        from app.models.web_search import DiscoveredProductUrl
        import json
        for url_data in discovered_url_data:
            disc = DiscoveredProductUrl(
                search_session_id=search_session_id,
                canonical_url=url_data["canonical_url"],
                original_urls=json.dumps(url_data["original_urls"]),
                platform_id=url_data.get("platform_id"),
                platform_name=None,
                title=None,
                snippet=None,
                source_providers=json.dumps(url_data["source_providers"]),
                source_query_ids=json.dumps(url_data["source_query_ids"]),
                extraction_status="pending",
            )
            db.add(disc)
        db.flush()

        # Batch extract metadata from discovered URLs
        from app.services.discovery.web_search.extraction import batch_extract_product_metadata
        extracted_products = await batch_extract_product_metadata(
            discovered_url_data,
            location=location,
        )

        # Update DiscoveredProductUrl records with extraction results
        for extracted in extracted_products:
            disc = db.query(DiscoveredProductUrl).filter(
                DiscoveredProductUrl.canonical_url == extracted.canonical_url,
                DiscoveredProductUrl.search_session_id == search_session_id,
            ).first()
            if disc:
                disc.extraction_status = extracted.extraction_status
                disc.extraction_error = extracted.extraction_error
                disc.extracted_metadata_json = json.dumps(extracted.raw_metadata)
                disc.title = extracted.title
                disc.brand = extracted.brand
                disc.platform_id = extracted.platform_id
                disc.platform_name = extracted.platform_name
                disc.extracted_at = datetime.now(timezone.utc)

        # Build discovered_products for pipeline
        discovered_products = []
        for extracted in extracted_products:
            if extracted.extraction_status in ("extracted", "partial") and extracted.title:
                discovered_products.append(
                    {
                        "product_name": extracted.title,
                        "brand": extracted.brand,
                        "quantity": extracted.quantity,
                        "variant": extracted.variant,
                        "image_url": extracted.image_url,
                        "platform": extracted.platform_name,
                        "platform_id": extracted.platform_id,
                        "price": extracted.price,
                        "mrp": extracted.mrp,
                        "currency": extracted.currency,
                        "availability": extracted.availability,
                        "verification_status": "discovered",
                        "extraction_status": extracted.extraction_status,
                        "original_url": extracted.canonical_url,
                        "source": "web_discovery",
                    }
                )

        stages.append(
            _build_stage(
                "web_discovery",
                "Discovering products on web",
                "completed" if discovered_products else "no_results",
                f"Generated {len(plan.queries)} queries ({plan.method}), found {len(product_urls)} URLs, "
                f"extracted {len(discovered_products)} products",
            )
        )

        return {
            "discovered_products": discovered_products,
            "discovered_count": len(discovered_products),
            "plan_method": plan.method,
            "queries_executed": len(plan.queries),
            "discovered_urls_by_platform": _group_discovered_urls_by_platform(discovered_products),
        }

    except Exception as exc:
        stages.append(
            _build_stage(
                "web_discovery",
                "Discovering products on web",
                "failed",
                str(exc)[:200],
            )
        )
        return {
            "discovered_products": [],
            "discovered_count": 0,
            "plan_method": "failed",
            "queries_executed": 0,
            "discovered_urls_by_platform": {},
        }


def _group_discovered_urls_by_platform(discovered_products: List[Dict[str, Any]]) -> Dict[str, List[str]]:
    """Group discovered product URLs by platform_id."""
    result: Dict[str, List[str]] = {}
    for prod in discovered_products:
        pid = prod.get("platform_id")
        url = prod.get("original_url")
        if pid and url:
            result.setdefault(pid, []).append(url)
    return result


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

    # Stage 2: Identifying the product & broad vs exact mode
    kw_tokens = [t for t in re.findall(r"[a-zA-Z0-9]+", (identified.get("keywords") or "").lower()) if len(t) >= 2]
    search_mode = (
        "broad"
        if (
            not is_url
            and not identified.get("brand")
            and not identified.get("quantity")
            and not identified.get("variant")
            and len(kw_tokens) <= 1
        )
        else "exact"
    )
    location_validation = validate_delivery_location(location)

    matched_products = _find_matching_products(
        db,
        keywords=identified.get("keywords") or identified.get("product_name"),
        brand=identified.get("brand"),
        quantity=identified.get("quantity"),
        url=clean_query if is_url else None,
        canonical_url=identified.get("url") if is_url else None,
    )
    primary_product = matched_products[0] if (matched_products and search_mode == "exact") else None
    if primary_product:
        identified["product_id"] = primary_product.id
        identified["product_name"] = primary_product.title
        identified["brand"] = identified["brand"] or primary_product.brand
        identified["quantity"] = identified["quantity"] or primary_product.pack_size
        identified["variant"] = identified["variant"] or primary_product.variant
        identified["image_url"] = identified["image_url"] or primary_product.image_url

    discovery_products: List[Dict[str, Any]] = []
    if search_mode == "broad" and matched_products:
        for prod in matched_products[:12]:
            lst = db.scalar(select(ProductListing).where(ProductListing.product_id == prod.id))
            obs = (
                db.scalar(
                    select(PriceObservation)
                    .where(PriceObservation.listing_id == lst.id)
                    .order_by(desc(PriceObservation.observed_at))
                )
                if lst
                else None
            )
            discovery_products.append(
                {
                    "product_id": prod.id,
                    "product_name": prod.title,
                    "brand": prod.brand,
                    "quantity": prod.pack_size,
                    "variant": prod.variant,
                    "image_url": prod.image_url,
                    "platform": lst.platform if lst else None,
                    "effective_price": float(obs.effective_price)
                    if obs
                    else (float(prod.extracted_price) if prod.extracted_price else None),
                    "currency": (obs.currency if obs else prod.extracted_currency) or "INR",
                    "verification_status": obs.verification_status if obs else "unverified",
                    "original_url": lst.original_url if lst else None,
                }
            )

    stages.append(
        _build_stage(
            "identifying_product",
            "Identifying the product",
            "completed" if (primary_product or discovery_products) else "no_results",
            primary_product.title
            if primary_product
            else (
                f"Broad discovery: {len(discovery_products)} product(s)"
                if discovery_products
                else (identified.get("product_name") or "No matching catalog product found")
            ),
        )
    )

    # Stage 2.5: Web Discovery (NEW)
    web_discovery_result = asyncio.run(
        _stage_web_discovery(
            db,
            identified=identified,
            location=location,
            search_session_id=session.id,
            stages=stages,
        )
    )
    discovered_products = web_discovery_result["discovered_products"]
    discovered_urls_by_platform = web_discovery_result["discovered_urls_by_platform"]

    # Merge discovered products with discovery_products
    if discovered_products:
        discovery_products = discovered_products + discovery_products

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

    # Stage 3: Searching available platforms (invoke all 10 platform adapters)
    search_term = (
        build_deduplicated_search_query(
            primary_product.brand if primary_product else identified.get("brand"),
            primary_product.title if primary_product else (identified.get("product_name") or identified.get("keywords") or clean_query),
            primary_product.pack_size if primary_product else identified.get("quantity"),
        )
        or clean_query
    )

    platform_statuses: List[Dict[str, Any]] = []
    adapter_results_by_pid: Dict[str, Dict[str, Any]] = {}
    for pid, adapter in PLATFORM_ADAPTERS.items():
        platform_discovered_urls = discovered_urls_by_platform.get(pid, [])
        ares = adapter.search_products(
            search_term,
            location=location,
            db=db,
            allow_network=True,
            discovered_urls=platform_discovered_urls,
        )
        adapter_results_by_pid[pid] = ares
        platform_statuses.append(
            {
                "platform_id": ares["platform_id"],
                "platform": ares["platform"],
                "parent_platform": ares["parent_platform"],
                "service_type": ares["service_type"],
                "status": ares["status"],
                "location_supported": ares.get("location_supported", True),
                "reason": ares["reason"],
                "listings_count": len(ares.get("listings", [])),
                "search_url": ares["search_url"],
            }
        )

    # Also merge any live extracted unverified listings when DB had no ProductListing
    seen_listing_urls = {
        (c.get("original_url") or "").lower() for c in (verified_cards + pending_cards) if c.get("original_url")
    }
    for pid, ares in adapter_results_by_pid.items():
        for raw_l in ares.get("listings", []):
            url_key = (raw_l.get("original_url") or "").lower()
            if url_key and url_key in seen_listing_urls:
                continue
            if raw_l.get("verification_status") == "extracted_unverified":
                pending_cards.append(
                    {
                        "listing_id": None,
                        "observation_id": None,
                        "product_id": raw_l.get("product_id"),
                        "product_name": raw_l.get("title") or search_term,
                        "brand": raw_l.get("brand"),
                        "quantity": raw_l.get("pack_size"),
                        "variant": raw_l.get("variant"),
                        "image_url": raw_l.get("image_url"),
                        "platform": raw_l.get("platform"),
                        "platform_id": raw_l.get("platform_id"),
                        "price": raw_l.get("price"),
                        "effective_price": raw_l.get("effective_price"),
                        "currency": raw_l.get("currency", "INR"),
                        "availability": raw_l.get("availability", "unknown"),
                        "verification_status": "extracted_unverified",
                        "is_fresh": False,
                        "is_exact_match": False,
                        "location": raw_l.get("location"),
                        "observed_at": datetime.now(timezone.utc).isoformat(),
                        "original_url": raw_l.get("original_url"),
                    }
                )
                if url_key:
                    seen_listing_urls.add(url_key)

    total_listings_found = len(verified_cards) + len(pending_cards) + len(discovery_products)
    adapters_with_results = sum(1 for p in platform_statuses if p["listings_count"] > 0)
    if total_listings_found == 0:
        search_stage_status = "no_results"
    elif adapters_with_results >= 2 or (search_mode == "broad" and len(discovery_products) > 0):
        search_stage_status = "completed"
    else:
        search_stage_status = "partially_completed"

    stages.append(
        _build_stage(
            "searching_platforms",
            "Searching available platforms",
            search_stage_status,
            f"Retrieved listings from {len(checked_platforms)} platform(s); "
            f"{sum(1 for p in platform_statuses if p['status'] in {'not_accessible', 'not_supported'})} platform(s) restricted/unsupported",
        )
    )

    # Stage 4: Matching equivalent products
    match_stage_status = "completed" if (verified_cards or pending_cards or alternatives or discovery_products) else "no_results"
    stages.append(
        _build_stage(
            "matching_products",
            "Matching equivalent products",
            match_stage_status,
            f"{len(verified_cards) + len(pending_cards)} exact listings, {len(alternatives)} alternatives, {len(discovery_products)} discovery items",
        )
    )

    # Stage 5: Verifying prices
    if verified_cards:
        verify_stage_status = "completed"
    elif pending_cards:
        verify_stage_status = "partially_completed"
    else:
        verify_stage_status = "no_results"
    stages.append(
        _build_stage(
            "verifying_prices",
            "Verifying prices",
            verify_stage_status,
            f"{len(verified_cards)} verified fresh, {len(pending_cards)} unverified/stale",
        )
    )

    # Stage 6: Comparing final prices
    verified_cards.sort(key=lambda c: c.get("effective_price") if c.get("effective_price") is not None else float("inf"))
    lowest_verified = _compute_lowest_verified_price(verified_cards) if search_mode == "exact" else None
    if lowest_verified:
        compare_stage_status = "completed"
    elif len(verified_cards) == 1 or discovery_products:
        compare_stage_status = "partially_completed"
    else:
        compare_stage_status = "no_results"
    stages.append(
        _build_stage(
            "comparing_prices",
            "Comparing final prices",
            compare_stage_status,
            lowest_verified["label"] if lowest_verified else "Need >= 2 fresh verified listings to confirm lowest price",
        )
    )

    # Unchecked platforms list for direct external search links
    covered_ids = {
        (c.get("platform_id") or "").lower() for c in (verified_cards + pending_cards)
    }
    covered_names = {
        (c.get("platform") or "").lower() for c in (verified_cards + pending_cards)
    }
    unchecked_platforms: List[Dict[str, Any]] = [
        p
        for p in platform_statuses
        if p["platform_id"].lower() not in covered_ids and p["platform"].lower() not in covered_names
    ]

    # Honest overall search status
    if lowest_verified or (search_mode == "broad" and len(discovery_products) > 0):
        overall_status = "completed"
    elif verified_cards or pending_cards or alternatives:
        overall_status = "partially_completed"
    else:
        overall_status = "no_results"

    empty_reason = None
    if overall_status == "no_results":
        empty_reason = (
            "No live or community-verified listings were retrieved across the 10 supported platforms. "
            "Quick-commerce platforms (Blinkit, Zepto, Swiggy Instamart, Flipkart Minutes, Amazon Now) "
            "restrict automated scraping, and no verified observations exist in the catalog yet."
        )

    last_verified_at = datetime.now(timezone.utc).isoformat()
    stages.append(_build_stage("preparing_results", "Preparing results", overall_status, "Ready"))

    web_discovery_summary = {
        "discovered_count": len(discovered_products),
        "plan_method": web_discovery_result.get("plan_method", "unknown"),
        "queries_executed": web_discovery_result.get("queries_executed", 0),
    }

    results_payload: Dict[str, Any] = {
        "search_id": session.id,
        "query": clean_query,
        "query_type": query_type,
        "search_mode": search_mode,
        "location": location,
        "location_validation": location_validation,
        "status": overall_status,
        "empty_reason": empty_reason,
        "last_verified_at": last_verified_at,
        "identified_product": identified,
        "checked_platforms_count": len(checked_platforms),
        "checked_platforms": checked_platforms,
        "platform_statuses": platform_statuses,
        "lowest_verified_price": lowest_verified,
        "verified_listings": verified_cards,
        "pending_listings": pending_cards,
        "discovery_products": discovery_products,
        "alternatives": alternatives,
        "unchecked_platforms": unchecked_platforms,
        "web_discovery": web_discovery_summary,
    }

    session.identified_product_json = _dumps(identified)
    session.status = overall_status
    session.current_stage = "preparing_results"
    session.stages_json = _dumps(stages)
    session.results_json = _dumps(results_payload)
    session.web_discovery_json = _dumps(web_discovery_summary)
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

    # Different quantity / pack size or alternatives query
    wants_diff_qty = any(w in msg_lower for w in ("quantity", "pack", "size", "larger", "smaller", "litre", "liter", "ml", "kg", "gram"))
    wants_alts = "alternative" in msg_lower or "similar" in msg_lower or wants_diff_qty
    if wants_diff_qty:
        ident = results.get("identified_product", {})
        brand = ident.get("brand")
        base_name = ident.get("product_name") or results.get("query") or ""
        first_token = next((t for t in re.findall(r"[a-zA-Z]+", base_name) if len(t) >= 3), None)
        stmt = select(Product).where(Product.is_removed.is_(False))
        if brand:
            stmt = stmt.where(Product.brand.ilike(f"%{brand}%"))
        elif first_token:
            stmt = stmt.where(Product.title.ilike(f"%{first_token}%"))
        qty_prods = list(db.scalars(stmt.limit(12)).all())
        existing_alt_ids = {a.get("product_id") for a in alternatives}
        for qp in qty_prods:
            if qp.id in existing_alt_ids or qp.id == ident.get("product_id"):
                continue
            qlst = db.scalar(select(ProductListing).where(ProductListing.product_id == qp.id))
            qdeal = db.scalar(
                select(VerifiedDeal).where(VerifiedDeal.product_id == qp.id, VerifiedDeal.status == "verified")
            )
            alternatives.append(
                {
                    "product_id": qp.id,
                    "product_name": qp.title,
                    "brand": qp.brand,
                    "quantity": qp.pack_size,
                    "image_url": qp.image_url,
                    "match_score": None,
                    "reason": "Different quantity / pack size",
                    "effective_price": float(qdeal.effective_price) if qdeal else None,
                    "currency": "INR",
                    "platform": qlst.platform if qlst else None,
                    "original_url": qlst.original_url if qlst else None,
                    "is_verified": bool(qdeal),
                }
            )
        applied_filters["quantity_variants"] = True
    elif wants_alts:
        applied_filters["focus"] = "alternatives"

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
