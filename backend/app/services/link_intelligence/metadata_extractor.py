from dataclasses import dataclass
from html.parser import HTMLParser
import json
import re
from typing import Any, Dict, List, Optional
from urllib.parse import urljoin

import httpx

from app.services.link_intelligence.image_extractor import extract_valid_image
from app.services.link_intelligence.jsonld_parser import parse_jsonld_product
from app.services.link_intelligence.price_extractor import ExtractedPrice, extract_structured_price
from app.services.link_intelligence.product_normalizer import (
    extract_pack_size,
    normalize_brand_and_title,
    sanitize_text,
)
from app.services.link_intelligence.url_validator import UnsafeUrlError, validate_product_url

MAX_RESPONSE_BYTES = 2_000_000  # 2.0 MB
MAX_REDIRECTS = 3
REQUEST_TIMEOUT_SECONDS = 7.0
ALLOWED_CONTENT_TYPES = ("text/html", "application/xhtml+xml")
NEXT_DATA_RE = re.compile(
    r'<script[^>]+id=["\']__NEXT_DATA__["\'][^>]*>(.*?)</script>',
    re.IGNORECASE | re.DOTALL,
)


class _MetaHTMLParser(HTMLParser):
    """Minimal, non-executing HTML metadata parser for <title>, <meta>, and <link> tags."""

    def __init__(self):
        super().__init__()
        self.meta: Dict[str, str] = {}
        self.in_title = False
        self.title_parts: list[str] = []

    def handle_starttag(self, tag: str, attrs):
        tag_l = tag.lower()
        if tag_l == "title":
            self.in_title = True
        elif tag_l == "meta":
            attr_map = {k.lower(): (v or "") for k, v in attrs if k}
            key = (attr_map.get("property") or attr_map.get("name") or "").strip().lower()
            itemprop = attr_map.get("itemprop", "").strip().lower()
            content = attr_map.get("content", "").strip()
            if key and content and key not in self.meta:
                self.meta[key] = content
            if itemprop and content and f"itemprop:{itemprop}" not in self.meta:
                self.meta[f"itemprop:{itemprop}"] = content
        elif tag_l == "link":
            attr_map = {k.lower(): (v or "") for k, v in attrs if k}
            rel = attr_map.get("rel", "").strip().lower()
            href = attr_map.get("href", "").strip()
            if rel == "image_src" and href and "link:image_src" not in self.meta:
                self.meta["link:image_src"] = href

    def handle_endtag(self, tag: str):
        if tag.lower() == "title":
            self.in_title = False

    def handle_data(self, data: str):
        if self.in_title and data:
            self.title_parts.append(data)

    @property
    def page_title(self) -> Optional[str]:
        joined = "".join(self.title_parts).strip()
        return joined or None


@dataclass
class ExtractedMetadata:
    title: Optional[str] = None
    description: Optional[str] = None
    brand: Optional[str] = None
    raw_category: Optional[str] = None
    sku: Optional[str] = None
    gtin: Optional[str] = None
    variant: Optional[str] = None
    pack_size: Optional[str] = None
    image_url: Optional[str] = None
    price: Optional[ExtractedPrice] = None
    extraction_source: str = "unavailable"
    status: str = "unavailable"  # extracted, partial, unavailable, restricted, error
    failure_reason: Optional[str] = None


def _extract_next_data_hints(html_text: str) -> Dict[str, Any]:
    """Safely extract public SSR product hints from __NEXT_DATA__ if present (no JS execution)."""
    m = NEXT_DATA_RE.search(html_text or "")
    if not m:
        return {}
    try:
        data = json.loads(m.group(1).strip())
    except json.JSONDecodeError:
        return {}

    images: List[str] = []
    offers: List[Dict[str, Any]] = []
    hints: Dict[str, Any] = {"images": images, "offers": offers}

    def _walk(obj: Any, depth: int = 0):
        if depth > 8:
            return
        if isinstance(obj, dict):
            if not hints.get("name") and isinstance(obj.get("productName"), str):
                hints["name"] = obj["productName"]
            if not hints.get("brand") and isinstance(obj.get("brandName"), str):
                hints["brand"] = obj["brandName"]
            if not hints.get("pack_size") and isinstance(obj.get("formattedPacksize"), str):
                hints["pack_size"] = obj["formattedPacksize"]
            for img_key in ("imageUrl", "primaryImage", "image"):
                val = obj.get(img_key)
                if isinstance(val, str) and val.startswith("http"):
                    images.append(val)
            if isinstance(obj.get("images"), list):
                for item in obj["images"]:
                    if isinstance(item, str) and item.startswith("http"):
                        images.append(item)
                    elif isinstance(item, dict) and isinstance(item.get("path"), str) and item["path"].startswith("http"):
                        images.append(item["path"])
            if obj.get("priceCurrency") and (obj.get("price") or obj.get("sellingPrice")):
                offers.append(
                    {
                        "price": obj.get("sellingPrice") or obj.get("price"),
                        "priceCurrency": obj.get("priceCurrency"),
                        "availability": obj.get("availability"),
                    }
                )
            for v in obj.values():
                _walk(v, depth + 1)
        elif isinstance(obj, list):
            for item in obj[:25]:
                _walk(item, depth + 1)

    _walk(data)
    return hints


def extract_metadata_from_html(html_text: str, base_url: str) -> ExtractedMetadata:
    """Extract product metadata from HTML strictly in priority order: JSON-LD -> OpenGraph -> HTML meta -> SSR hints."""
    parser = _MetaHTMLParser()
    try:
        parser.feed(html_text or "")
    except Exception:
        pass

    og_meta = parser.meta
    jsonld = parse_jsonld_product(html_text or "")
    next_hints = _extract_next_data_hints(html_text or "")

    raw_title = (
        jsonld.get("name")
        or og_meta.get("og:title")
        or og_meta.get("twitter:title")
        or next_hints.get("name")
        or parser.page_title
    )
    raw_desc = jsonld.get("description") or og_meta.get("og:description") or og_meta.get("description")
    raw_brand = (
        jsonld.get("brand")
        or og_meta.get("product:brand")
        or og_meta.get("og:brand")
        or next_hints.get("brand")
    )

    clean_brand, clean_title = normalize_brand_and_title(raw_brand, raw_title)
    clean_desc = sanitize_text(raw_desc, max_len=1500)
    pack_size = sanitize_text(next_hints.get("pack_size"), max_len=80) or extract_pack_size(clean_title, clean_desc)

    image_url = extract_valid_image(
        jsonld_images=jsonld.get("images") or [],
        og_meta=og_meta,
        base_url=base_url,
        extra_images=next_hints.get("images") or [],
    )
    price = extract_structured_price(
        jsonld_offers=(jsonld.get("offers") or []) + (next_hints.get("offers") or []),
        og_meta=og_meta,
    )

    if jsonld.get("name"):
        source = "jsonld"
    elif og_meta.get("og:title"):
        source = "opengraph"
    elif parser.page_title or og_meta.get("description"):
        source = "html_meta"
    else:
        source = "unavailable"

    if clean_title and (image_url or price.amount is not None or clean_desc):
        status = "extracted"
    elif clean_title or image_url or clean_desc:
        status = "partial"
    else:
        status = "unavailable"

    return ExtractedMetadata(
        title=clean_title,
        description=clean_desc,
        brand=clean_brand,
        raw_category=sanitize_text(jsonld.get("category"), max_len=80),
        sku=sanitize_text(jsonld.get("sku"), max_len=80),
        gtin=sanitize_text(jsonld.get("gtin"), max_len=40),
        variant=sanitize_text(jsonld.get("variant"), max_len=80),
        pack_size=pack_size,
        image_url=image_url,
        price=price,
        extraction_source=source,
        status=status,
    )


def fetch_public_html(url: str, *, resolve_dns: bool = True) -> tuple[str, str]:
    """Safely fetch public HTML with SSRF redirect re-validation, size cap, and timeouts."""
    current_url = url
    headers = {
        "User-Agent": "GatherCartLinkPreview/1.0 (+https://gathercart.app)",
        "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.1",
        "Accept-Language": "en-IN,en;q=0.9",
    }

    with httpx.Client(
        timeout=httpx.Timeout(REQUEST_TIMEOUT_SECONDS, connect=4.0),
        follow_redirects=False,
        headers=headers,
    ) as client:
        for _ in range(MAX_REDIRECTS + 1):
            validate_product_url(current_url, require_https=False, resolve_dns=resolve_dns)
            with client.stream("GET", current_url) as resp:
                if resp.status_code in {301, 302, 303, 307, 308}:
                    location = resp.headers.get("location")
                    if not location:
                        raise ValueError("Redirect missing location header.")
                    current_url = urljoin(current_url, location)
                    continue

                if resp.status_code in {401, 403, 429}:
                    raise PermissionError(f"Target site returned HTTP {resp.status_code} (restricted).")
                if resp.status_code >= 400:
                    raise ValueError(f"Target site returned HTTP {resp.status_code}.")

                ctype = (resp.headers.get("content-type") or "").lower()
                if not any(allowed in ctype for allowed in ALLOWED_CONTENT_TYPES):
                    raise ValueError("URL did not return an HTML page.")

                chunks = []
                total = 0
                for chunk in resp.iter_bytes():
                    total += len(chunk)
                    if total > MAX_RESPONSE_BYTES:
                        break
                    chunks.append(chunk)
                raw_bytes = b"".join(chunks)
                return raw_bytes.decode(resp.encoding or "utf-8", errors="replace"), current_url

    raise ValueError("Too many redirects.")
