import re
from typing import Optional
from urllib.parse import parse_qs, urlparse


def extract_platform_product_id(url: str, store_id: str) -> Optional[str]:
    """Extract stable platform product identifier when exposed in URL; returns None if absent."""
    parsed = urlparse(url or "")
    path = parsed.path or ""
    qs = parse_qs(parsed.query)

    if store_id.startswith("amazon"):
        m = re.search(r"/(?:dp|gp/product)/([A-Z0-9]{10})(?:[/?]|$)", path, re.IGNORECASE)
        if m:
            return m.group(1).upper()
    elif store_id.startswith("flipkart"):
        if "pid" in qs and qs["pid"]:
            return qs["pid"][0]
        m = re.search(r"/p/(itm[a-z0-9]+)", path, re.IGNORECASE)
        if m:
            return m.group(1)
    elif store_id == "zepto":
        m = re.search(r"/pvid/([0-9a-f-]+)", path, re.IGNORECASE)
        if m:
            return m.group(1)
    elif store_id == "blinkit":
        m = re.search(r"/prid/([a-z0-9-]+)", path, re.IGNORECASE)
        if m:
            return m.group(1)
    elif store_id in {"bigbasket", "bigbasket_now"}:
        m = re.search(r"/pd/(\d+)", path)
        if m:
            return m.group(1)
    elif store_id == "swiggy_instamart":
        m = re.search(r"/item/([a-z0-9-]+)", path, re.IGNORECASE)
        if m:
            return m.group(1)
    elif store_id == "myntra":
        m = re.search(r"/(\d{5,12})/buy(?:[/?]|$)", path, re.IGNORECASE)
        if m:
            return m.group(1)

    return None
