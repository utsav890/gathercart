import asyncio
import json
import re
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from app.services.discovery.web_search.deduplication import get_platform_for_url
from app.services.discovery.web_search.selectors import extract_with_platform_selectors
from app.services.link_intelligence.metadata_extractor import (
    extract_metadata_from_html,
    fetch_public_html,
)


@dataclass
class ExtractedProduct:
    canonical_url: str
    platform_id: Optional[str]
    platform_name: Optional[str]
    title: Optional[str]
    brand: Optional[str]
    quantity: Optional[str]
    variant: Optional[str]
    image_url: Optional[str]
    price: Optional[float]
    mrp: Optional[float]
    currency: str
    availability: Optional[str]
    extraction_status: str
    extraction_error: Optional[str]
    raw_metadata: Dict[str, Any]


# Load platform selectors
_PLATFORM_SELECTORS: Dict[str, Any] = {}

def _load_platform_selectors() -> Dict[str, Any]:
    global _PLATFORM_SELECTORS
    if not _PLATFORM_SELECTORS:
        import os
        selectors_path = os.path.join(
            os.path.dirname(__file__), "platform_selectors.json"
        )
        try:
            with open(selectors_path, "r") as f:
                _PLATFORM_SELECTORS = json.load(f)
        except Exception:
            _PLATFORM_SELECTORS = {}
    return _PLATFORM_SELECTORS


def extract_with_platform_selectors(
    html_text: str,
    url: str,
) -> Dict[str, Any]:
    """Extract metadata using platform-specific CSS selectors."""
    from bs4 import BeautifulSoup
    from urllib.parse import urlparse

    selectors_config = _load_platform_selectors()
    domain = urlparse(url).netloc.lower().replace("www.", "")

    # Find matching platform config
    config = None
    for platform_domain, pcfg in selectors_config.items():
        if platform_domain in domain:
            config = pcfg
            break

    if not config:
        return {}

    soup = BeautifulSoup(html_text, "html.parser")
    results: Dict[str, Any] = {}

    for field, selectors in config.get("selectors", {}).items():
        for selector in selectors:
            try:
                elements = soup.select(selector)
                if elements:
                    if field in ["price", "mrp"]:
                        text = elements[0].get_text(strip=True)
                        price_match = re.search(r"[\d,]+\.?\d*", text.replace(",", ""))
                        if price_match:
                            results[field] = float(price_match.group())
                            break
                    elif field == "image":
                        img = elements[0]
                        src = img.get("src") or img.get("data-src") or img.get("data-lazy")
                        if src and src.startswith("http"):
                            results[field] = src
                            break
                    else:
                        results[field] = elements[0].get_text(strip=True)
                        break
            except Exception:
                continue

    return results


async def extract_single_product(
    canonical_url: str,
    original_urls: List[str],
    source_providers: List[str],
    source_query_ids: List[str],
    location: Optional[str] = None,
) -> ExtractedProduct:
    """Extract metadata from a single product URL."""
    platform_id = get_platform_for_url(canonical_url)
    platform_name = platform_id.replace("_", " ").title() if platform_id else None

    result = ExtractedProduct(
        canonical_url=canonical_url,
        platform_id=platform_id,
        platform_name=platform_name,
        title=None,
        brand=None,
        quantity=None,
        variant=None,
        image_url=None,
        price=None,
        mrp=None,
        currency="INR",
        availability=None,
        extraction_status="extracting",
        extraction_error=None,
        raw_metadata={},
    )

    try:
        html_text, final_url = fetch_public_html(canonical_url, resolve_dns=False)
        meta = extract_metadata_from_html(html_text, final_url)

        # Try platform-specific selectors as fallback/enhancement
        platform_data = extract_with_platform_selectors(html_text, final_url)

        # Merge results (structured data takes priority for price)
        result.title = meta.title or platform_data.get("title")
        result.brand = meta.brand or platform_data.get("brand")
        result.image_url = meta.image_url or platform_data.get("image")
        result.price = (
            meta.price.amount if meta.price and meta.price.amount is not None else platform_data.get("price")
        )
        result.mrp = platform_data.get("mrp")
        result.currency = meta.price.currency if meta.price and meta.price.currency else "INR"
        result.availability = meta.price.availability if meta.price and meta.price.availability else platform_data.get("availability")
        result.quantity = meta.pack_size or platform_data.get("pack_size")
        result.variant = meta.variant or platform_data.get("variant")

        result.raw_metadata = {
            "structured": {
                "title": meta.title,
                "brand": meta.brand,
                "pack_size": meta.pack_size,
                "variant": meta.variant,
                "price": {
                    "amount": meta.price.amount if meta.price else None,
                    "currency": meta.price.currency if meta.price else None,
                    "availability": meta.price.availability if meta.price else None,
                } if meta.price else None,
            },
            "platform_selectors": platform_data,
        }

        if result.title and (result.price or result.image_url):
            result.extraction_status = "extracted"
        elif result.title:
            result.extraction_status = "partial"
        else:
            result.extraction_status = "not_product_page"

    except PermissionError as exc:
        result.extraction_status = "restricted"
        result.extraction_error = str(exc)
    except Exception as exc:
        result.extraction_status = "failed"
        result.extraction_error = str(exc)[:500]

    return result


async def batch_extract_product_metadata(
    discovered_urls: List[Dict[str, Any]],
    location: Optional[str] = None,
    max_concurrent: int = 5,
) -> List[ExtractedProduct]:
    """
    Batch extract metadata from discovered product URLs.

    Args:
        discovered_urls: List of dicts with keys:
            - canonical_url
            - original_urls (list)
            - source_providers (list)
            - source_query_ids (list)
        location: Optional delivery location
        max_concurrent: Max concurrent extractions

    Returns:
        List of ExtractedProduct
    """
    semaphore = asyncio.Semaphore(max_concurrent)

    async def extract_with_semaphore(url_data: Dict[str, Any]) -> ExtractedProduct:
        async with semaphore:
            return await extract_single_product(
                canonical_url=url_data["canonical_url"],
                original_urls=url_data["original_urls"],
                source_providers=url_data["source_providers"],
                source_query_ids=url_data["source_query_ids"],
                location=location,
            )

    tasks = [extract_with_semaphore(url_data) for url_data in discovered_urls]
    results = await asyncio.gather(*tasks, return_exceptions=True)

    # Handle exceptions
    extracted: List[ExtractedProduct] = []
    for i, result in enumerate(results):
        if isinstance(result, Exception):
            url_data = discovered_urls[i]
            extracted.append(
                ExtractedProduct(
                    canonical_url=url_data["canonical_url"],
                    platform_id=get_platform_for_url(url_data["canonical_url"]),
                    platform_name=None,
                    title=None,
                    brand=None,
                    quantity=None,
                    variant=None,
                    image_url=None,
                    price=None,
                    mrp=None,
                    currency="INR",
                    availability=None,
                    extraction_status="failed",
                    extraction_error=str(result)[:500],
                    raw_metadata={},
                )
            )
        else:
            extracted.append(result)

    return extracted