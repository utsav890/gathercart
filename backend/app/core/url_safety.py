from dataclasses import dataclass
import ipaddress
import re
from typing import Optional
from urllib.parse import parse_qsl, urlencode, urlparse, urlunparse

ALLOWED_SCHEMES = {"http", "https"}
BLOCKED_SCHEMES = {"javascript", "file", "data", "vbscript", "about", "blob"}

TRACKING_QUERY_PARAMS = {
    "utm_source",
    "utm_medium",
    "utm_campaign",
    "utm_term",
    "utm_content",
    "fbclid",
    "gclid",
    "ref",
    "ref_",
    "tag",
    "affid",
    "mc_cid",
    "mc_eid",
}

SHORTENER_DOMAINS = {
    "bit.ly",
    "tinyurl.com",
    "t.co",
    "goo.gl",
    "ow.ly",
    "is.gd",
    "buff.ly",
    "rb.gy",
    "shorturl.at",
}

PLATFORM_DOMAIN_MAP = {
    "amazon.in": "Amazon",
    "amazon.com": "Amazon",
    "amzn.to": "Amazon",
    "amzn.in": "Amazon",
    "flipkart.com": "Flipkart",
    "dl.flipkart.com": "Flipkart",
    "zeptonow.com": "Zepto",
    "zepto.com": "Zepto",
    "blinkit.com": "Blinkit",
    "swiggy.com": "Swiggy Instamart",
    "bigbasket.com": "BigBasket",
    "myntra.com": "Myntra",
    "ajio.com": "Ajio",
    "nykaa.com": "Nykaa",
    "meesho.com": "Meesho",
    "tatacliq.com": "Tata CLiQ",
    "croma.com": "Croma",
    "reliancedigital.in": "Reliance Digital",
    "jiomart.com": "JioMart",
    "ikea.com": "IKEA",
    "target.com": "Target",
    "walmart.com": "Walmart",
    "ebay.com": "eBay",
    "etsy.com": "Etsy",
}


@dataclass
class ValidatedUrl:
    url: str
    normalized_url: str
    domain: str
    inferred_platform: Optional[str]
    is_suspicious: bool
    warning_reason: Optional[str]


def _is_ip_address(host: str) -> bool:
    try:
        ipaddress.ip_address(host.strip("[]"))
        return True
    except ValueError:
        return False


def infer_platform_from_domain(domain: str) -> Optional[str]:
    clean = domain.lower().lstrip("www.")
    if clean in PLATFORM_DOMAIN_MAP:
        return PLATFORM_DOMAIN_MAP[clean]
    for known_domain, platform in PLATFORM_DOMAIN_MAP.items():
        if clean.endswith("." + known_domain):
            return platform
    return None


def validate_and_analyze_url(raw_url: str) -> ValidatedUrl:
    """Validate URL safety, normalize for deduplication, and detect suspicious patterns."""
    candidate = (raw_url or "").strip()
    if not candidate:
        raise ValueError("Product URL is required.")

    if len(candidate) > 2048:
        raise ValueError("Product URL is too long (max 2048 characters).")

    lower_candidate = candidate.lower()
    for scheme in BLOCKED_SCHEMES:
        if lower_candidate.startswith(f"{scheme}:"):
            raise ValueError(f"Blocked URL scheme '{scheme}:' is not permitted.")

    parsed = urlparse(candidate)
    scheme = parsed.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise ValueError("Only http:// and https:// product URLs are allowed.")

    if not parsed.netloc or not parsed.hostname:
        raise ValueError("Product URL must include a valid domain name.")

    if parsed.username or parsed.password:
        raise ValueError("URLs containing embedded credentials are not allowed.")

    hostname = parsed.hostname.lower()
    if hostname in {"localhost", "127.0.0.1", "0.0.0.0", "::1"} or hostname.endswith(".local"):
        raise ValueError("Local or internal network URLs are not permitted.")

    if not re.match(r"^[a-z0-9.-]+\.[a-z]{2,}$", hostname) and not _is_ip_address(hostname):
        raise ValueError("Product URL domain appears invalid.")

    warnings = []
    if scheme != "https":
        warnings.append("Uses unencrypted HTTP instead of HTTPS.")

    if _is_ip_address(hostname):
        warnings.append("Points directly to an IP address instead of a store domain.")

    clean_domain = hostname[4:] if hostname.startswith("www.") else hostname
    if clean_domain in SHORTENER_DOMAINS:
        warnings.append("Uses a URL shortener; destination cannot be verified before clicking.")

    if "xn--" in hostname:
        warnings.append("Contains punycode characters; verify the destination domain carefully.")

    # Normalize URL for duplicate detection (keep significant query params like product IDs)
    filtered_query = [
        (k, v)
        for k, v in parse_qsl(parsed.query, keep_blank_values=False)
        if k.lower() not in TRACKING_QUERY_PARAMS
    ]
    filtered_query.sort()
    normalized_path = parsed.path.rstrip("/") or "/"
    normalized_url = urlunparse(
        (
            "https",  # normalize scheme for deduplication
            clean_domain,
            normalized_path,
            "",
            urlencode(filtered_query),
            "",
        )
    )

    return ValidatedUrl(
        url=candidate,
        normalized_url=normalized_url,
        domain=clean_domain,
        inferred_platform=infer_platform_from_domain(clean_domain),
        is_suspicious=len(warnings) > 0,
        warning_reason=" ".join(warnings) if warnings else None,
    )
