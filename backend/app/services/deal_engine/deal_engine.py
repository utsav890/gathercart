from datetime import datetime, timezone
from decimal import Decimal
from typing import Optional

from sqlalchemy import desc, select
from sqlalchemy.orm import Session

from app.models.deals import PriceObservation, ProductListing, VerifiedDeal

QUALIFYING_STATUSES = {"verified", "community_confirmed"}


def _as_utc(dt: Optional[datetime]) -> Optional[datetime]:
    if not dt:
        return None
    return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)


def recalculate_deal_for_product(db: Session, product_id: str) -> Optional[VerifiedDeal]:
    """Qualify or expire a VerifiedDeal using the Cheapest-Only Feed Rule."""
    now = datetime.now(timezone.utc)
    listings = db.scalars(
        select(ProductListing).where(ProductListing.product_id == product_id)
    ).all()

    # Collect freshest qualifying observation per listing
    qualifying: list[tuple[ProductListing, PriceObservation]] = []
    for lst in listings:
        if lst.availability == "out_of_stock":
            continue
        obs = db.scalar(
            select(PriceObservation)
            .where(
                PriceObservation.listing_id == lst.id,
                PriceObservation.verification_status.in_(QUALIFYING_STATUSES),
            )
            .order_by(desc(PriceObservation.observed_at))
        )
        if not obs:
            continue
        exp = _as_utc(obs.expires_at)
        if exp and exp <= now:
            obs.verification_status = "expired"
            continue
        qualifying.append((lst, obs))

    existing_deal = db.scalar(select(VerifiedDeal).where(VerifiedDeal.product_id == product_id))

    # Must have at least 2 comparable verified listings from distinct platforms/listings
    if len(qualifying) < 2:
        if existing_deal:
            existing_deal.status = "expired"
            db.flush()
        return existing_deal

    qualifying.sort(key=lambda pair: pair[1].effective_price)
    cheapest_lst, cheapest_obs = qualifying[0]
    next_lst, next_obs = qualifying[1]

    # Strictly cheaper than at least one comparable verified listing
    if cheapest_obs.effective_price >= next_obs.effective_price:
        if existing_deal:
            existing_deal.status = "expired"
            db.flush()
        return existing_deal

    savings_amt = (next_obs.effective_price - cheapest_obs.effective_price).quantize(Decimal("0.01"))
    savings_pct = (
        (savings_amt / next_obs.effective_price) * Decimal("100")
        if next_obs.effective_price > 0
        else Decimal("0.00")
    ).quantize(Decimal("0.01"))

    distinct_stores = len({lst.platform for lst, _ in qualifying})

    if existing_deal:
        existing_deal.cheapest_listing_id = cheapest_lst.id
        existing_deal.cheapest_observation_id = cheapest_obs.id
        existing_deal.platform = cheapest_lst.platform
        existing_deal.comparison_count = len(qualifying)
        existing_deal.available_stores_count = distinct_stores
        existing_deal.cheapest_price = cheapest_obs.price
        existing_deal.competitor_price = next_obs.effective_price
        existing_deal.effective_price = cheapest_obs.effective_price
        existing_deal.savings_amount = savings_amt
        existing_deal.savings_percentage = savings_pct
        existing_deal.status = "active"
        existing_deal.verified_at = now
        existing_deal.expires_at = cheapest_obs.expires_at
        db.flush()
        return existing_deal

    deal = VerifiedDeal(
        product_id=product_id,
        cheapest_listing_id=cheapest_lst.id,
        cheapest_observation_id=cheapest_obs.id,
        platform=cheapest_lst.platform,
        comparison_count=len(qualifying),
        available_stores_count=distinct_stores,
        cheapest_price=cheapest_obs.price,
        competitor_price=next_obs.effective_price,
        effective_price=cheapest_obs.effective_price,
        savings_amount=savings_amt,
        savings_percentage=savings_pct,
        status="active",
        verified_at=now,
        expires_at=cheapest_obs.expires_at,
    )
    db.add(deal)
    db.flush()
    return deal


def expire_stale_deals(db: Session) -> int:
    """Expire stale price observations and recalculate affected deals."""
    now = datetime.now(timezone.utc)
    stale_obs = db.scalars(
        select(PriceObservation).where(
            PriceObservation.verification_status.in_(QUALIFYING_STATUSES),
            PriceObservation.expires_at.is_not(None),
            PriceObservation.expires_at <= now,
        )
    ).all()

    affected_products: set[str] = set()
    for obs in stale_obs:
        obs.verification_status = "expired"
        affected_products.add(obs.product_id)

    for pid in affected_products:
        recalculate_deal_for_product(db, pid)

    if affected_products:
        db.commit()
    return len(affected_products)
