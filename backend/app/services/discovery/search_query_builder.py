from typing import Dict, List

from app.services.discovery.adapters import PLATFORM_ADAPTERS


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
