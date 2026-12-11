from typing import Dict, List
from urllib.parse import quote_plus

PLATFORM_SEARCH_TEMPLATES: Dict[str, str] = {
    "Blinkit": "https://blinkit.com/s/?q={q}",
    "Zepto": "https://www.zepto.com/search?query={q}",
    "Swiggy Instamart": "https://www.swiggy.com/instamart/search?custom_back=true&query={q}",
    "BigBasket": "https://www.bigbasket.com/ps/?q={q}",
    "Amazon India": "https://www.amazon.in/s?k={q}",
    "Flipkart": "https://www.flipkart.com/search?q={q}",
}


def build_platform_search_links(query: str, exclude_platforms: set[str] | None = None) -> List[Dict[str, str]]:
    """Build external search links for platforms without a verified listing (never claimed as verified)."""
    encoded = quote_plus((query or "").strip())
    if not encoded:
        return []
    excluded = {p.lower() for p in (exclude_platforms or set())}
    links: List[Dict[str, str]] = []
    for platform, tmpl in PLATFORM_SEARCH_TEMPLATES.items():
        if platform.lower() in excluded:
            continue
        links.append(
            {
                "platform": platform,
                "search_url": tmpl.format(q=encoded),
                "link_type": "search_link",
                "note": "External search link — not a verified listing.",
            }
        )
    return links
