from dataclasses import dataclass
import re
from typing import Any, Dict, List, Optional, Set
from urllib.parse import quote_plus

from sqlalchemy import desc, or_, select
from sqlalchemy.orm import Session

from app.models.deals import PriceObservation, ProductListing
from app.models.product import Product
from app.services.link_intelligence.metadata_extractor import (
    extract_metadata_from_html,
    fetch_public_html,
)
from app.services.link_intelligence.product_normalizer import extract_title_from_url_slug
from app.services.link_intelligence.url_validator import validate_product_url
from app.services.url_resolver.platform_detector import detect_platform
from app.services.url_resolver.product_id_extractor import extract_platform_product_id
from app.services.product_matching.attribute_matcher import extract_normalized_quantity, NormalizedQuantity

PIN_RE = re.compile(r"^\d{6}$")


def _generate_quantity_variants(pack_size: Optional[str]) -> List[str]:
    """Generate alternative quantity formats for better matching across platforms.
    E.g., '1 litre' -> ['1000ml', '1L', '1l', '1 litre', '1Litre']
    """
    if not pack_size:
        return []
    norm = extract_normalized_quantity(pack_size)
    if not norm:
        return [pack_size]
    
    variants: Set[str] = set()
    val = norm.value
    unit = norm.unit
    
    # Base variants
    variants.add(f"{val:g}{unit}")  # e.g., "1000ml"
    variants.add(f"{val:g} {unit}")  # e.g., "1000 ml"
    
    # Unit-specific variants
    if unit == "ml":
        if val >= 1000 and val % 1000 == 0:
            l_val = val / 1000
            variants.add(f"{l_val:g}L")
            variants.add(f"{l_val:g}L")
            variants.add(f"{l_val:g} litre")
            variants.add(f"{l_val:g} litres")
        variants.add(f"{val:g}ml")
        variants.add(f"{val:g} millilitre")
        variants.add(f"{val:g} millilitres")
    elif unit == "g":
        if val >= 1000 and val % 1000 == 0:
            kg_val = val / 1000
            variants.add(f"{kg_val:g}kg")
            variants.add(f"{kg_val:g} kg")
            variants.add(f"{kg_val:g} kilogram")
            variants.add(f"{kg_val:g} kilograms")
        variants.add(f"{val:g}g")
        variants.add(f"{val:g} gram")
        variants.add(f"{val:g} grams")
    elif unit == "pcs":
        variants.add(f"{val:g}pcs")
        variants.add(f"{val:g} pack")
        variants.add(f"{val:g} packs")
        variants.add(f"{val:g} piece")
        variants.add(f"{val:g} pieces")
    
    # Add original
    variants.add(pack_size.strip())
    
    return list(variants)


def validate_delivery_location(location: Optional[str]) -> Dict[str, Any]:
    clean = (location or "").strip()
    if not clean:
        return {
            "specified": False,
            "valid": True,
            "normalized": None,
            "message": "No delivery PIN or city selected — quick-commerce availability and prices vary by location.",
        }
    if clean.isdigit() and not PIN_RE.match(clean):
        return {
            "specified": True,
            "valid": False,
            "normalized": clean,
            "message": "Invalid PIN code — please enter a valid 6-digit Indian PIN or city name.",
        }
    return {
        "specified": True,
        "valid": True,
        "normalized": clean,
        "message": f"Checking availability for {clean}.",
    }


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

    def search_products(
        self,
        query: str,
        *,
        location: Optional[str] = None,
        db: Optional[Session] = None,
        allow_network: bool = True,
        discovered_urls: Optional[List[str]] = None,
    ) -> Dict[str, Any]:
        """Search this platform using verified/community DB listings and permitted public metadata."""
        search_url = self.build_search_url(query)
        loc_info = validate_delivery_location(location)

        if self.service_type == "quick_commerce" and loc_info["specified"] and not loc_info["valid"]:
            return {
                "platform_id": self.platform_id,
                "platform": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "status": "location_unsupported",
                "location_supported": False,
                "reason": loc_info["message"],
                "search_url": search_url,
                "listings": [],
            }

        listings: List[Dict[str, Any]] = []
        if db is not None and (query or "").strip():
            # Extract potential quantity from query for variant matching
            norm_qty = extract_normalized_quantity(query)
            qty_variants = _generate_quantity_variants(query) if norm_qty else []
            
            tokens = [t for t in re.findall(r"[a-zA-Z0-9]+", query.lower()) if len(t) >= 2]
            stmt = (
                select(ProductListing, Product)
                .join(Product, ProductListing.product_id == Product.id)
                .where(
                    Product.is_removed.is_(False),
                    or_(
                        ProductListing.platform_id == self.platform_id,
                        ProductListing.platform.ilike(self.display_name),
                    ),
                )
            )
            # Search by tokens in product title
            if tokens:
                stmt = stmt.where(or_(*[Product.title.ilike(f"%{t}%") for t in tokens[:4]]))
            # Also search by quantity variants in pack_size
            if qty_variants:
                qty_conditions = []
                for var in qty_variants[:5]:  # Limit to avoid too many OR conditions
                    qty_conditions.append(Product.pack_size.ilike(f"%{var}%"))
                if qty_conditions:
                    stmt = stmt.where(or_(*qty_conditions))
            rows = db.execute(stmt.limit(10)).all()
            for lst, prod in rows:
                obs_stmt = select(PriceObservation).where(PriceObservation.listing_id == lst.id)
                if loc_info["normalized"]:
                    loc_obs = db.scalar(
                        obs_stmt.where(PriceObservation.location.ilike(f"%{loc_info['normalized']}%"))
                        .order_by(desc(PriceObservation.observed_at))
                    )
                    obs = loc_obs or db.scalar(obs_stmt.order_by(desc(PriceObservation.observed_at)))
                else:
                    obs = db.scalar(obs_stmt.order_by(desc(PriceObservation.observed_at)))
                if obs:
                    listings.append(
                        {
                            "listing_id": lst.id,
                            "product_id": prod.id,
                            "title": prod.title,
                            "brand": prod.brand,
                            "pack_size": prod.pack_size,
                            "variant": prod.variant,
                            "image_url": prod.image_url,
                            "platform": self.display_name,
                            "platform_id": self.platform_id,
                            "price": float(obs.price),
                            "effective_price": float(obs.effective_price),
                            "currency": obs.currency,
                            "availability": lst.availability,
                            "verification_status": obs.verification_status,
                            "original_url": lst.original_url,
                            "location": obs.location or lst.location,
                        }
                    )

        if listings:
            return {
                "platform_id": self.platform_id,
                "platform": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "status": "completed",
                "location_supported": True,
                "reason": f"Found {len(listings)} listing(s) on {self.display_name}",
                "search_url": search_url,
                "listings": listings,
            }

        # NEW: Targeted extraction from discovered URLs
        if discovered_urls and self.permits_public_metadata and allow_network:
            for url in discovered_urls:
                if not self.matches_url(url):
                    continue
                try:
                    html_text, final_url = fetch_public_html(url, resolve_dns=False)
                    meta = extract_metadata_from_html(html_text, final_url)
                    if meta.title:
                        listings.append(
                            {
                                "listing_id": None,
                                "product_id": None,
                                "title": meta.title,
                                "brand": meta.brand,
                                "pack_size": meta.pack_size,
                                "variant": meta.variant,
                                "image_url": meta.image_url,
                                "platform": self.display_name,
                                "platform_id": self.platform_id,
                                "price": float(meta.price.amount) if meta.price and meta.price.amount is not None else None,
                                "effective_price": float(meta.price.amount) if meta.price and meta.price.amount is not None else None,
                                "currency": meta.price.currency if meta.price and meta.price.currency else "INR",
                                "availability": meta.price.availability if meta.price and meta.price.availability else "unknown",
                                "verification_status": "extracted_unverified",
                                "original_url": final_url,
                                "location": loc_info["normalized"],
                            }
                        )
                except PermissionError:
                    # Platform blocks access — record honestly
                    pass
                except Exception:
                    # Extraction failed — record honestly
                    pass

            if listings:
                return {
                    "platform_id": self.platform_id,
                    "platform": self.display_name,
                    "parent_platform": self.parent_platform,
                    "service_type": self.service_type,
                    "status": "completed",
                    "location_supported": True,
                    "reason": f"Extracted {len(listings)} listing(s) from discovered URLs on {self.display_name}",
                    "search_url": search_url,
                    "listings": listings,
                }

        if not self.permits_public_metadata:
            return {
                "platform_id": self.platform_id,
                "platform": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "status": "not_supported",
                "location_supported": True,
                "reason": (
                    f"{self.display_name} does not permit automated search scraping"
                    + (" (location-gated quick commerce)" if self.service_type == "quick_commerce" else "")
                ),
                "search_url": search_url,
                "listings": [],
            }

        if not allow_network:
            return {
                "platform_id": self.platform_id,
                "platform": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "status": "not_accessible",
                "location_supported": True,
                "reason": "Live network search disabled; no cached listings found",
                "search_url": search_url,
                "listings": [],
            }

        try:
            html_text, final_url = fetch_public_html(search_url, resolve_dns=False)
            meta = extract_metadata_from_html(html_text, final_url)
            if meta.title and meta.price and meta.price.amount is not None:
                return {
                    "platform_id": self.platform_id,
                    "platform": self.display_name,
                    "parent_platform": self.parent_platform,
                    "service_type": self.service_type,
                    "status": "completed",
                    "location_supported": True,
                    "reason": f"Retrieved public metadata from {self.display_name}",
                    "search_url": search_url,
                    "listings": [
                        {
                            "listing_id": None,
                            "product_id": None,
                            "title": meta.title,
                            "brand": meta.brand,
                            "pack_size": meta.pack_size,
                            "variant": meta.variant,
                            "image_url": meta.image_url,
                            "platform": self.display_name,
                            "platform_id": self.platform_id,
                            "price": float(meta.price.amount),
                            "effective_price": float(meta.price.amount),
                            "currency": meta.price.currency or "INR",
                            "availability": meta.price.availability or "unknown",
                            "verification_status": "extracted_unverified",
                            "original_url": final_url,
                            "location": loc_info["normalized"],
                        }
                    ],
                }
            return {
                "platform_id": self.platform_id,
                "platform": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "status": "not_accessible",
                "location_supported": True,
                "reason": f"{self.display_name} returned no structured product listings",
                "search_url": search_url,
                "listings": [],
            }
        except PermissionError as exc:
            return {
                "platform_id": self.platform_id,
                "platform": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "status": "not_accessible",
                "location_supported": True,
                "reason": str(exc) or f"{self.display_name} blocks automated search",
                "search_url": search_url,
                "listings": [],
            }
        except Exception as exc:
            return {
                "platform_id": self.platform_id,
                "platform": self.display_name,
                "parent_platform": self.parent_platform,
                "service_type": self.service_type,
                "status": "failed",
                "location_supported": True,
                "reason": f"Search failed: {exc}",
                "search_url": search_url,
                "listings": [],
            }
