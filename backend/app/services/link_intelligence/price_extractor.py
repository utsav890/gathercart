from dataclasses import dataclass
from datetime import datetime, timezone
from decimal import Decimal, InvalidOperation
import re
from typing import Any, Dict, List, Optional

VALID_CURRENCIES = {"INR", "USD", "EUR", "GBP", "CAD", "AUD", "JPY", "SGD", "AED"}
CURRENCY_SYMBOL_MAP = {
    "₹": "INR",
    "rs": "INR",
    "rs.": "INR",
    "$": "USD",
    "€": "EUR",
    "£": "GBP",
}


@dataclass
class ExtractedPrice:
    amount: Optional[Decimal]
    currency: Optional[str]
    price_type: str  # structured_offer, low_price, opengraph_price, unknown
    extraction_source: str  # jsonld_offer, opengraph_meta, unavailable
    verification_status: str  # structured_metadata_unverified, unknown
    confidence: float
    availability: Optional[str]
    extracted_at: datetime


def _parse_decimal(value: Any) -> Optional[Decimal]:
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            d = Decimal(str(value))
            return d if d > 0 else None
        except InvalidOperation:
            return None
    if isinstance(value, str):
        s = value.strip()
        # Reject EMI, monthly, discount, or range strings
        if any(tok in s.lower() for tok in ("/mo", "emi", "%", "off", "save")):
            return None
        # Allow optional leading currency symbol/code in structured offer fields (e.g. "₹1,499.00")
        s = re.sub(r"^(?:₹|\$|€|£|INR|USD|EUR|GBP|Rs\.?)\s*", "", s, flags=re.IGNORECASE)
        cleaned = re.sub(r"[,\s]", "", s)
        if not re.match(r"^\d+(\.\d{1,2})?$", cleaned):
            return None
        try:
            d = Decimal(cleaned)
            return d if d > 0 else None
        except InvalidOperation:
            return None
    return None


def _normalize_availability(raw: Optional[str]) -> Optional[str]:
    if not raw or not isinstance(raw, str):
        return None
    low = raw.lower()
    if "instock" in low or "in_stock" in low or "available" in low:
        return "In Stock"
    if "outofstock" in low or "out_of_stock" in low or "soldout" in low:
        return "Out of Stock"
    if "preorder" in low:
        return "Pre-order"
    return None


def _normalize_currency(raw: Optional[str]) -> Optional[str]:
    if not raw or not isinstance(raw, str):
        return None
    cleaned = raw.strip()
    upper = cleaned.upper()
    if upper in VALID_CURRENCIES:
        return upper
    return CURRENCY_SYMBOL_MAP.get(cleaned.lower())


def extract_structured_price(
    *,
    jsonld_offers: List[Dict[str, Any]],
    og_meta: Dict[str, str],
) -> ExtractedPrice:
    """Extract price strictly from structured JSON-LD offers or Open Graph price meta."""
    now = datetime.now(timezone.utc)

    for offer in jsonld_offers or []:
        currency = _normalize_currency(offer.get("priceCurrency"))
        availability = _normalize_availability(
            offer.get("availability") if isinstance(offer.get("availability"), str) else None
        )

        amount = _parse_decimal(offer.get("price"))
        if amount is not None and currency:
            return ExtractedPrice(
                amount=amount,
                currency=currency,
                price_type="structured_offer",
                extraction_source="jsonld_offer",
                verification_status="structured_metadata_unverified",
                confidence=0.85,
                availability=availability,
                extracted_at=now,
            )

        low_price = _parse_decimal(offer.get("lowPrice"))
        if low_price is not None and currency:
            return ExtractedPrice(
                amount=low_price,
                currency=currency,
                price_type="low_price",
                extraction_source="jsonld_aggregate_offer",
                verification_status="structured_metadata_unverified",
                confidence=0.75,
                availability=availability,
                extracted_at=now,
            )

    og_amount_raw = (
        og_meta.get("product:price:amount")
        or og_meta.get("og:price:amount")
        or og_meta.get("itemprop:price")
    )
    og_curr_raw = (
        og_meta.get("product:price:currency")
        or og_meta.get("og:price:currency")
        or og_meta.get("itemprop:pricecurrency")
    )
    og_amount = _parse_decimal(og_amount_raw)
    og_curr = _normalize_currency(og_curr_raw)

    if og_amount is not None and og_curr:
        return ExtractedPrice(
            amount=og_amount,
            currency=og_curr,
            price_type="opengraph_price",
            extraction_source="opengraph_meta",
            verification_status="structured_metadata_unverified",
            confidence=0.7,
            availability=_normalize_availability(og_meta.get("product:availability") or og_meta.get("itemprop:availability")),
            extracted_at=now,
        )

    return ExtractedPrice(
        amount=None,
        currency=None,
        price_type="unknown",
        extraction_source="unavailable",
        verification_status="unknown",
        confidence=0.0,
        availability=None,
        extracted_at=now,
    )
