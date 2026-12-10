from typing import Dict, List, Optional
from urllib.parse import urljoin

from app.services.link_intelligence.url_validator import UnsafeUrlError, validate_product_url


def extract_valid_image(
    *,
    jsonld_images: List[str],
    og_meta: Dict[str, str],
    base_url: str,
    extra_images: Optional[List[str]] = None,
) -> Optional[str]:
    """Select the first valid, safe HTTPS/HTTP image URL from structured metadata."""
    candidates: List[str] = []
    candidates.extend(jsonld_images or [])

    for key in (
        "og:image:secure_url",
        "og:image:url",
        "og:image",
        "twitter:image:src",
        "twitter:image",
        "itemprop:image",
        "link:image_src",
    ):
        val = og_meta.get(key)
        if val:
            candidates.append(val)

    if extra_images:
        candidates.extend(extra_images)

    for raw in candidates:
        resolved = urljoin(base_url, raw.strip())
        try:
            validated = validate_product_url(resolved, require_https=False, resolve_dns=False)
            if validated.scheme in {"https", "http"}:
                return validated.original_url
        except UnsafeUrlError:
            continue

    return None
