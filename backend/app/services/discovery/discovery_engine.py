from datetime import datetime, timezone
from typing import Any, Dict, List

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.deals import PriceObservation, ProductListing
from app.models.product import Product
from app.services.discovery.search_query_builder import (
    build_deduplicated_search_query,
    build_platform_search_links,
)
from app.services.product_matching.product_matcher import match_products

QUALIFYING_STATUSES = {"verified", "community_confirmed"}


def _is_fresh(obs: PriceObservation, now: datetime) -> bool:
    if obs.verification_status not in QUALIFYING_STATUSES:
        return False
    if not obs.expires_at:
        return True
    exp = obs.expires_at if obs.expires_at.tzinfo else obs.expires_at.replace(tzinfo=timezone.utc)
    return exp > now


def get_product_comparison(db: Session, product: Product, location: str | None = None) -> Dict[str, Any]:
    """Compare all verified & pending listings for a product, plus search links and alternatives."""
    now = datetime.now(timezone.utc)
    listings = db.scalars(
        select(ProductListing).where(ProductListing.product_id == product.id)
    ).all()

    verified_listings: List[Dict[str, Any]] = []
    pending_listings: List[Dict[str, Any]] = []
    checked_platforms: set[str] = set()
    loc_clean = (location or "").strip().lower()

    for lst in listings:
        checked_platforms.add(lst.platform)
        obs_stmt = select(PriceObservation).where(PriceObservation.listing_id == lst.id)
        if loc_clean:
            loc_obs = db.scalar(
                obs_stmt.where(PriceObservation.location.ilike(f"%{loc_clean}%"))
                .order_by(desc(PriceObservation.observed_at))
            )
            latest_obs = loc_obs or db.scalar(obs_stmt.order_by(desc(PriceObservation.observed_at)))
        else:
            latest_obs = db.scalar(obs_stmt.order_by(desc(PriceObservation.observed_at)))
        if not latest_obs:
            continue

        obs_loc = (latest_obs.location or lst.location or "").strip()
        location_matched = bool(loc_clean and loc_clean in obs_loc.lower())

        entry = {
            "listing_id": lst.id,
            "observation_id": latest_obs.id,
            "platform": lst.platform,
            "platform_id": lst.platform_id,
            "parent_platform": lst.parent_platform,
            "service_type": lst.service_type,
            "original_url": lst.original_url,
            "availability": lst.availability,
            "location": obs_loc or None,
            "location_matched": location_matched,
            "price": latest_obs.price,
            "mrp": latest_obs.mrp,
            "delivery_fee": latest_obs.delivery_fee,
            "handling_fee": latest_obs.handling_fee,
            "effective_price": latest_obs.effective_price,
            "currency": latest_obs.currency,
            "source": latest_obs.source,
            "verification_status": latest_obs.verification_status,
            "observed_at": latest_obs.observed_at,
            "expires_at": latest_obs.expires_at,
            "is_fresh": _is_fresh(latest_obs, now),
        }

        if _is_fresh(latest_obs, now) and lst.availability != "out_of_stock":
            verified_listings.append(entry)
        else:
            pending_listings.append(entry)

    verified_listings.sort(key=lambda x: x["effective_price"])

    # Find alternative products (different brands with similar name/quantity)
    candidates = db.scalars(
        select(Product).where(Product.id != product.id, Product.is_removed.is_(False)).limit(40)
    ).all()
    alternatives: List[Dict[str, Any]] = []
    base_dict = {
        "title": product.title,
        "brand": product.brand,
        "pack_size": product.pack_size,
        "variant": product.variant,
    }
    for cand in candidates:
        res = match_products(
            base_dict,
            {
                "title": cand.title,
                "brand": cand.brand,
                "pack_size": cand.pack_size,
                "variant": cand.variant,
            },
        )
        if res["match_status"] == "alternative_product":
            alternatives.append(
                {
                    "product_id": cand.id,
                    "title": cand.title,
                    "brand": cand.brand,
                    "pack_size": cand.pack_size,
                    "match_score": res["match_score"],
                }
            )

    query_text = build_deduplicated_search_query(product.brand, product.title, product.pack_size)
    search_links = build_platform_search_links(query_text, exclude_platforms=checked_platforms)

    return {
        "product_id": product.id,
        "title": product.title,
        "brand": product.brand,
        "pack_size": product.pack_size,
        "variant": product.variant,
        "checked_stores_count": len(checked_platforms),
        "verified_listings": verified_listings,
        "other_listings": pending_listings,
        "alternative_products": alternatives[:6],
        "external_search_links": search_links,
    }
