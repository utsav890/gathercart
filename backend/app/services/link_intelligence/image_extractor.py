from typing import Dict, List, Optional
from urllib.parse import urljoin

from app.services.link_intelligence.url_validator import UnsafeUrlError, validate_product_url


def extract_valid_image(
    *,
    jsonld_images: List[str],
    og_meta: Dict[str, str],
    base_url: str,
) -> Optional[str]:
    """Select the first valid, safe HTTPS/HTTP image URL from structured metadata."""
    candidates: List[str] = []
    candidates.extend(jsonld_images or [])

    for key in ("og:image:secure_url", "og:image", "twitter:image"):
        val = og_meta.get(key)
        if val:
            candidates.append(val)

    for raw in candidates:
        resolved = urljoin(base_url, raw.strip())
        try:
            validated = validate_product_url(resolved, require_https=False, resolve_dns=False)
            if validated.scheme == "https":
                return validated.original_url
        except UnsafeUrlError:
            continue

    return None
