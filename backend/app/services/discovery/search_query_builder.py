import re
from typing import Dict, List, Optional

from app.services.discovery.adapters import PLATFORM_ADAPTERS
from app.services.product_matching.attribute_matcher import extract_normalized_quantity, NormalizedQuantity


def build_deduplicated_search_query(
    brand: Optional[str],
    title: Optional[str],
    pack_size: Optional[str] = None,
) -> str:
    """Build a clean search query without duplicating brand prefix or pack size.
    Also normalizes quantity units for better matching across platforms."""
    clean_title = " ".join((title or "").split())
    clean_brand = " ".join((brand or "").split())
    
    # Normalize pack_size/quantity for consistent matching
    norm_pack: Optional[NormalizedQuantity] = extract_normalized_quantity(pack_size) if pack_size else None
    if norm_pack:
        # Use standardized format: value + base_unit (e.g., "1000ml" instead of "1 litre")
        clean_pack = f"{norm_pack.value:g}{norm_pack.unit}"
    else:
        clean_pack = " ".join((pack_size or "").split())

    parts: List[str] = []
    if clean_brand:
        if not clean_title or not re.match(rf"^{re.escape(clean_brand)}\b", clean_title, re.IGNORECASE):
            parts.append(clean_brand)
    if clean_title:
        parts.append(clean_title)

    combined = " ".join(parts).strip()
    if clean_pack:
        compact_combined = re.sub(r"\s+", "", combined).lower()
        compact_pack = re.sub(r"\s+", "", clean_pack).lower()
        if compact_pack and compact_pack not in compact_combined:
            combined = f"{combined} {clean_pack}".strip()

    return " ".join(combined.split())


def build_platform_search_links(query: str, exclude_platforms: set[str] | None = None) -> List[Dict[str, str]]:
    """Build external search links via platform adapters for platforms without verified listings."""
    clean_q = (query or "").strip()
    if not clean_q:
        return []
    excluded = {p.lower() for p in (exclude_platforms or set())}
    links: List[Dict[str, str]] = []
    for adapter in PLATFORM_ADAPTERS.values():
        if adapter.display_name.lower() in excluded or adapter.platform_id in excluded:
            continue
        links.append(
            {
                "platform_id": adapter.platform_id,
                "platform": adapter.display_name,
                "parent_platform": adapter.parent_platform,
                "service_type": adapter.service_type,
                "search_url": adapter.build_search_url(clean_q),
                "link_type": "search_link",
                "note": "External search link — not a verified listing.",
            }
        )
    return links
