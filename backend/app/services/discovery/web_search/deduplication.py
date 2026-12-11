import re
from typing import List, Set
from urllib.parse import urlparse, parse_qs, urlunparse


TRACKING_PARAMS: Set[str] = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "gclid",
    "fbclid",
    "msclkid",
    "ref",
    "source",
    "affid",
    "tag",
    "pid",
    "afid",
    "campaign_id",
    "ad_id",
    "creative_id",
    "irgwc",
    "irclickid",
    "sharedid",
    "clickid",
    "networkid",
    "merchantid",
    "adposition",
    "creative",
    "device",
    "matchtype",
    "targetid",
    "adgroupid",
    "campaignid",
    "feeditemid",
    "loc_physical_ms",
    "loc_interest_ms",
    "gbraid",
    "wbraid",
}


def normalize_url(url: str) -> str:
    """Canonicalize URL: lowercase domain, remove tracking params, sort query params."""
    try:
        parsed = urlparse(url)
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        if netloc.startswith("www."):
            netloc = netloc[4:]

        query_params = parse_qs(parsed.query, keep_blank_values=True)
        filtered = {
            k: v for k, v in query_params.items()
            if k.lower() not in TRACKING_PARAMS
        }
        sorted_query = "&".join(
            f"{k}={v[0]}" for k, v in sorted(filtered.items())
        )
        return urlunparse((scheme, netloc, parsed.path, parsed.params, sorted_query, ""))
    except Exception:
        return url


def is_shopping_domain(url: str, allowed_domains: List[str]) -> bool:
    """Check if URL domain matches allowed shopping platforms."""
    try:
        domain = urlparse(url).netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        return any(allowed in domain for allowed in allowed_domains)
    except Exception:
        return False


def deduplicate_urls(urls: List[str]) -> List[str]:
    """Deduplicate by normalized URL, preserve first occurrence order."""
    seen: Set[str] = set()
    result: List[str] = []
    for url in urls:
        norm = normalize_url(url)
        if norm not in seen:
            seen.add(norm)
            result.append(url)
    return result


def filter_product_urls(
    urls: List[str],
    allowed_domains: List[str],
    product_patterns: List[str] = None,
) -> List[str]:
    """Filter URLs to likely product pages only."""
    if product_patterns is None:
        product_patterns = [
            "/prn/", "/product/", "/pn/", "/pd/", "/p/", "/dp/",
            "/gp/product/", "/buy/", "/item/", "/prid/", "/pvid/",
        ]

    filtered: List[str] = []
    for url in urls:
        if not is_shopping_domain(url, allowed_domains):
            continue
        path = urlparse(url).path.lower()
        if any(pattern in path for pattern in product_patterns):
            filtered.append(url)
    return filtered


PLATFORM_DOMAINS = {
    "blinkit": ["blinkit.com"],
    "zepto": ["zepto.com"],
    "instamart": ["instamart.swiggy.com", "swiggy.com"],
    "flipkart_minutes": ["flipkart.com/minutes", "minutes.flipkart.com"],
    "flipkart": ["flipkart.com"],
    "amazon_now": ["amazon.in/now", "fresh.amazon.in"],
    "amazon": ["amazon.in"],
    "bigbasket_now": ["bigbasket.com/bbnow", "bbnow.in"],
    "bigbasket": ["bigbasket.com"],
    "myntra": ["myntra.com"],
}


def get_all_allowed_domains() -> List[str]:
    """Get flat list of all allowed shopping domains."""
    domains: List[str] = []
    for domain_list in PLATFORM_DOMAINS.values():
        domains.extend(domain_list)
    return domains


def get_platform_for_url(url: str) -> Optional[str]:
    """Determine platform_id from URL."""
    try:
        domain = urlparse(url).netloc.lower()
        if domain.startswith("www."):
            domain = domain[4:]
        path = urlparse(url).path.lower()

        for platform_id, domains in PLATFORM_DOMAINS.items():
            if any(d in domain for d in domains):
                return platform_id
    except Exception:
        pass
    return None