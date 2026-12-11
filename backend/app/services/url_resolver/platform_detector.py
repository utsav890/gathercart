from dataclasses import dataclass
from typing import Optional
from urllib.parse import urlparse


@dataclass(frozen=True)
class PlatformIdentity:
    platform_id: str
    display_name: str
    parent_platform: str
    service_type: str  # quick_commerce, scheduled_grocery, ecommerce, fashion_ecommerce
    canonical_domain: str
    extraction_support_status: str
    limitation_note: Optional[str] = None


def detect_platform(url_or_domain: str, path: Optional[str] = None) -> PlatformIdentity:
    """Independently identify platform, parent company, and service type from URL or domain+path."""
    raw = (url_or_domain or "").strip()
    if "://" in raw:
        parsed = urlparse(raw)
        domain = (parsed.hostname or "").lower()
        req_path = (parsed.path or "").lower()
    else:
        domain = raw.lower()
        req_path = (path or "").lower()

    if domain.startswith("www."):
        domain = domain[4:]

    # 1. Flipkart Minutes vs Standard Flipkart
    if domain == "minutes.flipkart.com" or (
        domain.endswith("flipkart.com")
        and any(seg in req_path for seg in ("/minutes", "/flipkart-minutes"))
    ):
        return PlatformIdentity(
            platform_id="flipkart_minutes",
            display_name="Flipkart Minutes",
            parent_platform="Flipkart",
            service_type="quick_commerce",
            canonical_domain="flipkart.com",
            extraction_support_status="restricted_manual_fallback",
            limitation_note="Flipkart Minutes uses location-gated availability; verify price and PIN manually.",
        )

    if domain == "flipkart.com" or domain.endswith(".flipkart.com"):
        return PlatformIdentity(
            platform_id="flipkart",
            display_name="Flipkart",
            parent_platform="Flipkart",
            service_type="ecommerce",
            canonical_domain="flipkart.com",
            extraction_support_status="restricted_manual_fallback",
            limitation_note="Flipkart restricts automated crawlers; enter or verify details manually.",
        )

    # 2. Amazon Now vs Standard Amazon India
    if domain == "now.amazon.in" or (
        domain.endswith("amazon.in")
        and any(seg in req_path for seg in ("/amazon-now", "/now/", "/fresh"))
    ):
        return PlatformIdentity(
            platform_id="amazon_now",
            display_name="Amazon Now",
            parent_platform="Amazon",
            service_type="quick_commerce",
            canonical_domain="amazon.in",
            extraction_support_status="restricted_manual_fallback",
            limitation_note="Amazon Now uses hyperlocal delivery availability; verify price and PIN manually.",
        )

    if domain == "amazon.in" or domain.endswith(".amazon.in") or domain == "amzn.in":
        return PlatformIdentity(
            platform_id="amazon_india",
            display_name="Amazon India",
            parent_platform="Amazon",
            service_type="ecommerce",
            canonical_domain="amazon.in",
            extraction_support_status="restricted_manual_fallback",
            limitation_note="Amazon India restricts automated metadata retrieval; enter or verify details manually.",
        )

    # 3. BigBasket Now vs Standard BigBasket
    if domain == "bbnow.bigbasket.com" or (
        domain.endswith("bigbasket.com")
        and any(seg in req_path for seg in ("/bbnow", "/now/"))
    ):
        return PlatformIdentity(
            platform_id="bigbasket_now",
            display_name="BigBasket Now",
            parent_platform="BigBasket",
            service_type="quick_commerce",
            canonical_domain="bigbasket.com",
            extraction_support_status="best_effort_public",
            limitation_note="BigBasket Now pricing and stock depend on delivery PIN.",
        )

    if domain == "bigbasket.com" or domain.endswith(".bigbasket.com"):
        return PlatformIdentity(
            platform_id="bigbasket",
            display_name="BigBasket",
            parent_platform="BigBasket",
            service_type="scheduled_grocery",
            canonical_domain="bigbasket.com",
            extraction_support_status="best_effort_public",
            limitation_note="BigBasket pricing varies by city/PIN; verify observed price manually.",
        )

    # 4. Blinkit
    if domain == "blinkit.com" or domain.endswith(".blinkit.com"):
        return PlatformIdentity(
            platform_id="blinkit",
            display_name="Blinkit",
            parent_platform="Blinkit",
            service_type="quick_commerce",
            canonical_domain="blinkit.com",
            extraction_support_status="restricted_manual_fallback",
            limitation_note="Blinkit uses location-gated availability; enter or verify details manually.",
        )

    # 5. Zepto
    if domain in {"zepto.com", "zeptonow.com"} or domain.endswith(".zepto.com") or domain.endswith(".zeptonow.com"):
        return PlatformIdentity(
            platform_id="zepto",
            display_name="Zepto",
            parent_platform="Zepto",
            service_type="quick_commerce",
            canonical_domain=domain,
            extraction_support_status="best_effort_public",
            limitation_note="Zepto pricing varies by delivery PIN; verify observed price manually.",
        )

    # 6. Swiggy Instamart
    if domain == "swiggy.com" or domain.endswith(".swiggy.com"):
        return PlatformIdentity(
            platform_id="swiggy_instamart",
            display_name="Swiggy Instamart",
            parent_platform="Swiggy",
            service_type="quick_commerce",
            canonical_domain="swiggy.com",
            extraction_support_status="restricted_manual_fallback",
            limitation_note="Swiggy Instamart requires location context; verify price and PIN manually.",
        )

    # 7. Myntra
    if domain == "myntra.com" or domain.endswith(".myntra.com"):
        return PlatformIdentity(
            platform_id="myntra",
            display_name="Myntra",
            parent_platform="Myntra",
            service_type="fashion_ecommerce",
            canonical_domain="myntra.com",
            extraction_support_status="restricted_manual_fallback",
            limitation_note="Myntra restricts automated retrieval; enter or verify details manually.",
        )

    return PlatformIdentity(
        platform_id="other",
        display_name="Other Store",
        parent_platform="Other",
        service_type="ecommerce",
        canonical_domain=domain or "unknown",
        extraction_support_status="best_effort_public",
    )
