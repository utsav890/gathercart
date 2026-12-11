from dataclasses import dataclass
from typing import Any, Dict, Optional
from urllib.parse import quote_plus

from app.services.link_intelligence.metadata_extractor import extract_metadata_from_html
from app.services.link_intelligence.product_normalizer import extract_title_from_url_slug
from app.services.link_intelligence.url_validator import validate_product_url
from app.services.url_resolver.platform_detector import detect_platform
from app.services.url_resolver.product_id_extractor import extract_platform_product_id


@dataclass
class BasePlatformAdapter:
    platform_id: str
    display_name: str
    parent_platform: str
    service_type: str
    search_url_template: str
    permits_public_metadata: bool = False

    def matches_url(self, url: str) -> bool:
        return detect_platform(url).platform_id == self.platform_id

    def normalize_url(self, url: str) -> str:
        return validate_product_url(url, require_https=False, resolve_dns=False).canonical_url

    def extract_product_id(self, url: str) -> Optional[str]:
        return extract_platform_product_id(url, self.platform_id)

    def build_search_url(self, query: str) -> str:
        encoded = quote_plus((query or "").strip())
        return self.search_url_template.format(q=encoded)

    def extract_metadata(self, html_text: Optional[str], url: str) -> Dict[str, Any]:
        """Extract permitted metadata without bypassing protections; falls back to URL slug."""
        if html_text and self.permits_public_metadata:
            meta = extract_metadata_from_html(html_text, url)
            return {
                "platform_id": self.platform_id,
                "display_name": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "external_product_id": self.extract_product_id(url),
                "title": meta.title or extract_title_from_url_slug(url),
                "brand": meta.brand,
                "image_url": meta.image_url,
                "price": meta.price.amount if meta.price else None,
                "currency": meta.price.currency if meta.price else None,
                "availability": meta.price.availability if meta.price else None,
                "source_attribution": f"{self.display_name} ({meta.extraction_source})",
            }

        return {
            "platform_id": self.platform_id,
            "display_name": self.display_name,
            "parent_platform": self.parent_platform,
            "service_type": self.service_type,
            "external_product_id": self.extract_product_id(url),
            "title": extract_title_from_url_slug(url),
            "brand": None,
            "image_url": None,
            "price": None,
            "currency": None,
            "availability": None,
            "source_attribution": f"{self.display_name} (url_slug_fallback)",
        }
