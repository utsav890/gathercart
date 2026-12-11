from dataclasses import dataclass
import hashlib
from typing import Optional
from urllib.parse import urlparse

from app.services.link_intelligence.store_detector import StoreInfo, detect_store
from app.services.link_intelligence.url_validator import ValidatedLink, validate_product_url
from app.services.url_resolver.product_id_extractor import extract_platform_product_id


@dataclass
class ResolvedProductUrl:
    original_url: str
    canonical_url: str
    domain: str
    store: StoreInfo
    platform_product_id: Optional[str]
    fingerprint: str
    is_suspicious: bool
    warning_reason: Optional[str]


def resolve_product_url(raw_url: str, *, resolve_dns: bool = False) -> ResolvedProductUrl:
    """Validate URL (SSRF-safe), detect platform, extract ID, and build fingerprint."""
    validated: ValidatedLink = validate_product_url(
        raw_url, require_https=False, resolve_dns=resolve_dns
    )
    path = urlparse(validated.original_url).path
    store = detect_store(validated.domain, path)
    pid = extract_platform_product_id(validated.original_url, store.store_id)

    fp_source = f"{store.store_id}:{pid}" if pid else validated.canonical_url
    fingerprint = hashlib.sha256(fp_source.encode("utf-8")).hexdigest()[:24]

    return ResolvedProductUrl(
        original_url=validated.original_url,
        canonical_url=validated.canonical_url,
        domain=validated.domain,
        store=store,
        platform_product_id=pid,
        fingerprint=fingerprint,
        is_suspicious=validated.is_suspicious,
        warning_reason=validated.warning_reason,
    )
