from datetime import datetime, timezone
import json
import re
from typing import Any, Dict, Optional
from urllib.parse import urlparse

from sqlalchemy.orm import Session

from app.services.ai.nemotron_provider import NemotronProvider
from app.services.link_intelligence.category_classifier import classify_product_category
from app.services.link_intelligence.duplicate_detector import detect_duplicate_product
from app.services.link_intelligence.metadata_extractor import (
    ExtractedMetadata,
    extract_metadata_from_html,
    fetch_public_html,
)
from app.services.link_intelligence.product_normalizer import (
    extract_brand_from_url,
    extract_pack_size,
    extract_title_from_url_slug,
)
from app.services.link_intelligence.store_detector import StoreInfo, detect_store
from app.services.link_intelligence.url_validator import ValidatedLink, validate_product_url
from app.services.serializers import build_product_summary


NEMOTRON_LINK_PROMPT = (
    "You are GatherCart's Smart Product Link Intelligence extractor. "
    "Given a shopping product URL, store name, and any extracted metadata, extract a strict JSON object with keys: "
    "title (string or null), brand (string or null), category (string or null), description (string or null), "
    "variant (string or null), pack_size (string or null), tags (comma-separated string of 2-5 keywords or null). "
    "RULES: Only infer from the provided URL and metadata. Never invent prices, image URLs, or availability. Return ONLY valid JSON."
)


def _enrich_metadata_with_nemotron(
    raw_url: str,
    store_name: str,
    meta: ExtractedMetadata,
) -> Optional[Dict[str, Any]]:
    provider = NemotronProvider()
    if not provider.is_configured:
        return None
    context = {
        "url": raw_url,
        "store": store_name,
        "title": meta.title,
        "brand": meta.brand,
        "description": meta.description,
        "raw_category": meta.raw_category,
        "variant": meta.variant,
        "pack_size": meta.pack_size,
    }
    try:
        raw = provider.chat_completion(
            [
                {"role": "system", "content": NEMOTRON_LINK_PROMPT},
                {"role": "user", "content": json.dumps(context)},
            ],
            temperature=0.0,
            max_tokens=260,
        )
        if not raw:
            return None
        m = re.search(r"\{.*\}", raw, re.DOTALL)
        return json.loads(m.group(0) if m else raw)
    except Exception:
        return None


def generate_link_preview(
    db: Session,
    *,
    raw_url: str,
    viewer_id: Optional[str] = None,
    resolve_dns: bool = False,
    allow_network_fetch: bool = True,
) -> dict:
    """Run full Smart Link Intelligence pipeline for a pasted URL without auto-publishing."""
    validated: ValidatedLink = validate_product_url(
        raw_url, require_https=False, resolve_dns=resolve_dns
    )
    store: StoreInfo = detect_store(validated.domain, urlparse(validated.original_url).path)
    now = datetime.now(timezone.utc)

    meta = ExtractedMetadata()
    should_fetch = (
        allow_network_fetch
        and store.extraction_support_status != "restricted_manual_fallback"
        and not validated.is_suspicious
    )

    if not allow_network_fetch:
        meta.status = "unavailable"
        meta.failure_reason = "Network fetch disabled."
    elif store.extraction_support_status == "restricted_manual_fallback":
        meta.status = "restricted"
        meta.failure_reason = store.limitation_note
    elif validated.is_suspicious:
        meta.status = "restricted"
        meta.failure_reason = validated.warning_reason
    else:
        try:
            html_text, final_url = fetch_public_html(validated.original_url, resolve_dns=resolve_dns)
            meta = extract_metadata_from_html(html_text, final_url)
        except PermissionError as exc:
            meta.status = "restricted"
            meta.failure_reason = str(exc)
        except Exception as exc:
            meta.status = "error"
            meta.failure_reason = str(exc)

    # Fallback: infer readable title, brand & pack size from URL slug when metadata is missing
    inferred_from_slug = False
    if not meta.title:
        slug_title = extract_title_from_url_slug(validated.original_url)
        if slug_title:
            meta.title = slug_title
            inferred_from_slug = True
            if not meta.pack_size:
                meta.pack_size = extract_pack_size(slug_title)

    inferred_brand = False
    if not meta.brand:
        url_brand = extract_brand_from_url(validated.original_url, meta.title)
        if url_brand:
            meta.brand = url_brand
            inferred_brand = True

    ai_enriched = False
    ai_tags: Optional[str] = None
    ai_data = _enrich_metadata_with_nemotron(validated.original_url, store.store_name, meta)
    if ai_data:
        ai_enriched = True
        if (not meta.title or inferred_from_slug) and ai_data.get("title"):
            meta.title = str(ai_data["title"]).strip()[:200]
            inferred_from_slug = False
        if not meta.brand and ai_data.get("brand"):
            meta.brand = str(ai_data["brand"]).strip()[:100]
            inferred_brand = False
        if not meta.description and ai_data.get("description"):
            meta.description = str(ai_data["description"]).strip()[:600]
        if not meta.variant and ai_data.get("variant"):
            meta.variant = str(ai_data["variant"]).strip()[:100]
        if not meta.pack_size and ai_data.get("pack_size"):
            meta.pack_size = str(ai_data["pack_size"]).strip()[:80]
        if not meta.raw_category and ai_data.get("category"):
            meta.raw_category = str(ai_data["category"]).strip()[:100]
        if ai_data.get("tags"):
            tags_val = ai_data["tags"]
            ai_tags = ", ".join(tags_val) if isinstance(tags_val, list) else str(tags_val)
            ai_tags = ai_tags.strip()[:300] or None

    classification = classify_product_category(
        title=meta.title,
        description=meta.description,
        raw_category=meta.raw_category,
        brand=meta.brand,
        url_path=urlparse(validated.original_url).path,
    )

    dup = detect_duplicate_product(
        db,
        canonical_url=validated.canonical_url,
        original_url=validated.original_url,
        gtin=meta.gtin,
        brand=meta.brand,
        title=meta.title,
        variant=meta.variant,
    )

    price_amount = meta.price.amount if meta.price else None
    price_currency = meta.price.currency if meta.price else None
    price_type = meta.price.price_type if meta.price else "unknown"
    price_source = meta.price.extraction_source if meta.price else "unavailable"
    price_verification = meta.price.verification_status if meta.price else "unknown"

    title_status = (
        "needs_review"
        if inferred_from_slug
        else ("auto_detected" if meta.title else "unavailable")
    )

    field_statuses: Dict[str, str] = {
        "store": "auto_detected" if store.store_id != "other" else "needs_review",
        "title": title_status,
        "description": "auto_detected" if meta.description else "unavailable",
        "brand": "needs_review" if inferred_brand else ("auto_detected" if meta.brand else "unavailable"),
        "image_url": "auto_detected" if meta.image_url else "unavailable",
        "category": "auto_detected" if classification.category_slug != "other" else "needs_review",
        "price": "auto_detected" if price_amount is not None else "unavailable",
        "variant": "auto_detected" if meta.variant else "unavailable",
        "pack_size": "auto_detected" if meta.pack_size else "unavailable",
    }

    return {
        "original_url": validated.original_url,
        "canonical_url": validated.canonical_url,
        "domain": validated.domain,
        "is_suspicious": validated.is_suspicious,
        "warning_reason": validated.warning_reason,
        "store": {
            "store_id": store.store_id,
            "store_name": store.store_name,
            "canonical_domain": store.canonical_domain,
            "logo_ref": store.logo_ref,
            "extraction_support_status": store.extraction_support_status,
            "capabilities": store.capabilities,
            "limitation_note": store.limitation_note,
        },
        "extraction": {
            "status": meta.status,
            "source": meta.extraction_source,
            "failure_reason": meta.failure_reason,
            "checked_at": now,
        },
        "detected": {
            "title": meta.title,
            "description": meta.description,
            "brand": meta.brand,
            "image_url": meta.image_url,
            "category_slug": classification.category_slug,
            "category_name": classification.category_name,
            "classification_method": classification.method,
            "classification_confidence": classification.confidence,
            "sku": meta.sku,
            "gtin": meta.gtin,
            "variant": meta.variant,
            "pack_size": meta.pack_size,
            "tags": ai_tags,
            "ai_enriched": ai_enriched,
            "price": price_amount,
            "currency": price_currency,
            "price_type": price_type,
            "price_source": price_source,
            "availability": meta.price.availability if meta.price else None,
            "price_verification_status": price_verification,
            "price_disclaimer": (
                "Structured metadata price — not independently verified."
                if price_amount is not None
                else "Not available — enter observed price manually if known."
            ),
        },
        "field_statuses": field_statuses,
        "duplicate": {
            "exists": dup.exists,
            "match_type": dup.match_type,
            "existing_product": build_product_summary(db, dup.product, viewer_id)
            if dup.product
            else None,
        },
    }
