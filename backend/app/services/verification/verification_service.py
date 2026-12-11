from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.deals import DealConfirmation, PriceObservation
from app.services.deal_engine.deal_engine import recalculate_deal_for_product
from app.services.pricing.price_observation_service import compute_evidence_hash


def confirm_price_observation(
    db: Session,
    *,
    observation: PriceObservation,
    user_id: str,
    evidence_url: str | None = None,
) -> tuple[PriceObservation, int]:
    """Add an independent community confirmation, rejecting duplicate user or duplicate evidence."""
    if observation.user_id == user_id:
        raise ValueError("You cannot confirm your own price submission.")

    existing_user = db.scalar(
        select(DealConfirmation).where(
            DealConfirmation.observation_id == observation.id,
            DealConfirmation.user_id == user_id,
        )
    )
    if existing_user:
        raise ValueError("You have already confirmed this price observation.")

    ev_hash = compute_evidence_hash(evidence_url)
    if ev_hash:
        if observation.evidence_hash and ev_hash == observation.evidence_hash:
            raise ValueError("Duplicate evidence cannot be used as an independent confirmation.")
        dup_ev = db.scalar(
            select(DealConfirmation).where(
                DealConfirmation.observation_id == observation.id,
                DealConfirmation.evidence_hash == ev_hash,
            )
        )
        if dup_ev:
            raise ValueError("This evidence has already been submitted for this observation.")

    db.add(
        DealConfirmation(
            observation_id=observation.id,
            user_id=user_id,
            evidence_hash=ev_hash,
        )
    )
    db.flush()

    count = (
        db.scalar(
            select(func.count(DealConfirmation.id)).where(
                DealConfirmation.observation_id == observation.id
            )
        )
        or 0
    )

    if count >= 2 and observation.verification_status == "pending":
        observation.verification_status = "community_confirmed"
        recalculate_deal_for_product(db, observation.product_id)

    db.commit()
    db.refresh(observation)
    return observation, count
