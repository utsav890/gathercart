from datetime import datetime, timedelta, timezone
from decimal import Decimal
import hashlib
from typing import Optional

from sqlalchemy.orm import Session

from app.models.deals import PriceObservation, ProductListing

DEFAULT_OBSERVATION_TTL_HOURS = 48


def compute_effective_price(
    price: Decimal,
    delivery_fee: Decimal = Decimal("0.00"),
    handling_fee: Decimal = Decimal("0.00"),
) -> Decimal:
    return (price + delivery_fee + handling_fee).quantize(Decimal("0.01"))


def compute_evidence_hash(evidence_url: Optional[str]) -> Optional[str]:
    if not evidence_url or not evidence_url.strip():
        return None
    return hashlib.sha256(evidence_url.strip().encode("utf-8")).hexdigest()


def create_price_observation(
    db: Session,
    *,
    product_id: str,
    listing: ProductListing,
    user_id: Optional[str],
    price: Decimal,
    mrp: Optional[Decimal] = None,
    delivery_fee: Decimal = Decimal("0.00"),
    handling_fee: Decimal = Decimal("0.00"),
    currency: str = "INR",
    location: Optional[str] = None,
    source: str = "community",
    verification_method: str = "manual_submission",
    evidence_url: Optional[str] = None,
    verification_status: str = "pending",
    ttl_hours: int = DEFAULT_OBSERVATION_TTL_HOURS,
    observed_at: Optional[datetime] = None,
) -> PriceObservation:
    now = observed_at or datetime.now(timezone.utc)
    if now.tzinfo is None:
        now = now.replace(tzinfo=timezone.utc)

    discount_pct = None
    if mrp is not None and mrp > price and mrp > 0:
        discount_pct = ((mrp - price) / mrp * Decimal("100")).quantize(Decimal("0.01"))

    effective = compute_effective_price(price, delivery_fee, handling_fee)
    obs = PriceObservation(
        product_id=product_id,
        listing_id=listing.id,
        user_id=user_id,
        platform=listing.platform,
        price=price,
        mrp=mrp,
        discount_percent=discount_pct,
        delivery_fee=delivery_fee,
        handling_fee=handling_fee,
        effective_price=effective,
        currency=currency.upper(),
        location=location.strip() if location else None,
        source=source,
        verification_method=verification_method,
        evidence_url=evidence_url.strip() if evidence_url else None,
        evidence_hash=compute_evidence_hash(evidence_url),
        verification_status=verification_status,
        observed_at=now,
        expires_at=now + timedelta(hours=ttl_hours),
    )
    db.add(obs)
    db.flush()
    return obs
