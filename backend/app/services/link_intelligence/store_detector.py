from dataclasses import dataclass, field
from typing import Dict, List, Literal, Optional

from app.services.url_resolver.platform_detector import detect_platform

ExtractionSupportStatus = Literal[
    "permitted_public_metadata",
    "restricted_manual_fallback",
    "best_effort_public",
]


@dataclass(frozen=True)
class StoreInfo:
    store_id: str
    store_name: str
    canonical_domain: str
    logo_ref: Optional[str]
    extraction_support_status: ExtractionSupportStatus
    capabilities: List[str] = field(default_factory=list)
    limitation_note: Optional[str] = None


# Registry of known stores. Recognizing a domain does NOT mean automated scraping is permitted.
STORE_REGISTRY: Dict[str, StoreInfo] = {
    "amazon.in": StoreInfo(
        store_id="amazon_in",
        store_name="Amazon India",
        canonical_domain="amazon.in",
        logo_ref="amazon",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Amazon India restricts automated metadata retrieval; enter or verify details manually.",
    ),
    "amazon.com": StoreInfo(
        store_id="amazon_com",
        store_name="Amazon",
        canonical_domain="amazon.com",
        logo_ref="amazon",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Amazon restricts automated metadata retrieval; enter or verify details manually.",
    ),
    "flipkart.com": StoreInfo(
        store_id="flipkart",
        store_name="Flipkart",
        canonical_domain="flipkart.com",
        logo_ref="flipkart",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Flipkart blocks automated crawlers; enter or verify details manually.",
    ),
    "myntra.com": StoreInfo(
        store_id="myntra",
        store_name="Myntra",
        canonical_domain="myntra.com",
        logo_ref="myntra",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Myntra restricts automated page retrieval; enter or verify details manually.",
    ),
    "ajio.com": StoreInfo(
        store_id="ajio",
        store_name="Ajio",
        canonical_domain="ajio.com",
        logo_ref="ajio",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Ajio restricts automated page retrieval; enter or verify details manually.",
    ),
    "meesho.com": StoreInfo(
        store_id="meesho",
        store_name="Meesho",
        canonical_domain="meesho.com",
        logo_ref="meesho",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Meesho restricts automated page retrieval; enter or verify details manually.",
    ),
    "nykaa.com": StoreInfo(
        store_id="nykaa",
        store_name="Nykaa",
        canonical_domain="nykaa.com",
        logo_ref="nykaa",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Nykaa restricts automated page retrieval; enter or verify details manually.",
    ),
    "croma.com": StoreInfo(
        store_id="croma",
        store_name="Croma",
        canonical_domain="croma.com",
        logo_ref="croma",
        extraction_support_status="best_effort_public",
        capabilities=["store_identification", "jsonld", "opengraph", "manual_entry"],
    ),
    "reliancedigital.in": StoreInfo(
        store_id="reliance_digital",
        store_name="Reliance Digital",
        canonical_domain="reliancedigital.in",
        logo_ref="reliancedigital",
        extraction_support_status="best_effort_public",
        capabilities=["store_identification", "jsonld", "opengraph", "manual_entry"],
    ),
    "zeptonow.com": StoreInfo(
        store_id="zepto",
        store_name="Zepto",
        canonical_domain="zeptonow.com",
        logo_ref="zepto",
        extraction_support_status="best_effort_public",
        capabilities=["store_identification", "opengraph", "url_canonicalization", "manual_entry"],
        limitation_note="Zepto pricing varies by delivery PIN; verify observed price manually.",
    ),
    "zepto.com": StoreInfo(
        store_id="zepto",
        store_name="Zepto",
        canonical_domain="zepto.com",
        logo_ref="zepto",
        extraction_support_status="best_effort_public",
        capabilities=["store_identification", "opengraph", "url_canonicalization", "manual_entry"],
        limitation_note="Zepto pricing varies by delivery PIN; verify observed price manually.",
    ),
    "swiggy.com": StoreInfo(
        store_id="swiggy_instamart",
        store_name="Swiggy Instamart",
        canonical_domain="swiggy.com",
        logo_ref="swiggy",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Swiggy Instamart requires app/location context; enter or verify details manually.",
    ),
    "blinkit.com": StoreInfo(
        store_id="blinkit",
        store_name="Blinkit",
        canonical_domain="blinkit.com",
        logo_ref="blinkit",
        extraction_support_status="restricted_manual_fallback",
        capabilities=["store_identification", "url_canonicalization", "manual_entry"],
        limitation_note="Blinkit uses location-gated availability; enter or verify details manually.",
    ),
    "ikea.com": StoreInfo(
        store_id="ikea",
        store_name="IKEA",
        canonical_domain="ikea.com",
        logo_ref="ikea",
        extraction_support_status="permitted_public_metadata",
        capabilities=["store_identification", "jsonld", "opengraph", "manual_entry"],
    ),
    "bigbasket.com": StoreInfo(
        store_id="bigbasket",
        store_name="BigBasket",
        canonical_domain="bigbasket.com",
        logo_ref="bigbasket",
        extraction_support_status="best_effort_public",
        capabilities=["store_identification", "jsonld", "opengraph", "manual_entry"],
        limitation_note="BigBasket pricing varies by city/PIN; verify observed price manually.",
    ),
    "jiomart.com": StoreInfo(
        store_id="jiomart",
        store_name="JioMart",
        canonical_domain="jiomart.com",
        logo_ref="jiomart",
        extraction_support_status="best_effort_public",
        capabilities=["store_identification", "jsonld", "opengraph", "manual_entry"],
        limitation_note="JioMart pricing varies by delivery PIN; verify observed price manually.",
    ),
}


def detect_store(domain: str, path: str = "") -> StoreInfo:
    """Identify store metadata and extraction support status from canonical domain and optional path."""
    clean = (domain or "").lower().strip()
    if clean.startswith("www."):
        clean = clean[4:]

    plat = detect_platform(clean, path)
    if plat.platform_id != "other":
        return StoreInfo(
            store_id=plat.platform_id,
            store_name=plat.display_name,
            canonical_domain=plat.canonical_domain,
            logo_ref=plat.platform_id,
            extraction_support_status=plat.extraction_support_status,  # type: ignore[arg-type]
            capabilities=["store_identification", "url_canonicalization", "manual_entry"],
            limitation_note=plat.limitation_note,
        )

    if clean in STORE_REGISTRY:
        return STORE_REGISTRY[clean]

    for known_domain, info in STORE_REGISTRY.items():
        if clean.endswith("." + known_domain):
            return info

    return StoreInfo(
        store_id="other",
        store_name="Other Store",
        canonical_domain=clean or "unknown",
        logo_ref=None,
        extraction_support_status="best_effort_public",
        capabilities=["jsonld", "opengraph", "html_meta", "manual_entry"],
    )
