import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user, rate_limit_action, require_moderator
from app.core.database import get_db
from app.models import Category, Product, ProductLink, User
from app.models.deals import (
    DealConfirmation,
    DealReport,
    PriceObservation,
    ProductListing,
    SharedProduct,
    VerifiedDeal,
)
from app.schemas.deals import (
    DealConfirmRequest,
    DealModerateRequest,
    DealReportRequest,
    DealSubmitRequest,
    MatchCheckRequest,
    PendingObservationOut,
    VerifiedDealOut,
)
from app.services.deal_engine.deal_engine import recalculate_deal_for_product
from app.services.discovery.discovery_engine import get_product_comparison
from app.services.link_intelligence.duplicate_detector import detect_duplicate_product
from app.services.link_intelligence.product_normalizer import extract_title_from_url_slug
from app.services.link_intelligence.url_validator import UnsafeUrlError, validate_product_url
from app.services.pricing.price_observation_service import create_price_observation
from app.services.product_matching.product_matcher import match_products
from app.services.serializers import build_product_summary
from app.services.url_resolver.product_resolver import resolve_product_url
from app.services.verification.verification_service import confirm_price_observation

router = APIRouter(tags=["Cheapest Deals & Comparison"])


@router.get("/deals", response_model=List[VerifiedDealOut])
def list_verified_deals(
    category: Optional[str] = Query(default=None, max_length=80),
    platform: Optional[str] = Query(default=None, max_length=80),
    limit: int = Query(default=30, ge=1, le=100),
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    """Cheapest-Only Deal Feed: returns ONLY qualified, active, verified deals."""
    stmt = (
        select(VerifiedDeal)
        .join(Product, Product.id == VerifiedDeal.product_id)
        .where(VerifiedDeal.status == "active", Product.is_removed.is_(False))
    )

    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if not cat:
            return []
        stmt = stmt.where(Product.category_id == cat.id)

    if platform:
        stmt = stmt.where(VerifiedDeal.platform.ilike(platform.strip()))

    deals = db.scalars(
        stmt.order_by(
            desc(VerifiedDeal.savings_percentage),
            desc(VerifiedDeal.savings_amount),
            desc(VerifiedDeal.verified_at),
        ).limit(limit)
    ).all()

    viewer_id = viewer.id if viewer else None
    out: List[VerifiedDealOut] = []
    for d in deals:
        prod = db.get(Product, d.product_id)
        lst = db.get(ProductListing, d.cheapest_listing_id)
        if not prod or not lst:
            continue
        out.append(
            VerifiedDealOut(
                id=d.id,
                product_id=d.product_id,
                platform=d.platform,
                comparison_count=d.comparison_count,
                available_stores_count=d.available_stores_count,
                cheapest_price=d.cheapest_price,
                competitor_price=d.competitor_price,
                effective_price=d.effective_price,
                savings_amount=d.savings_amount,
                savings_percentage=d.savings_percentage,
                status=d.status,
                verified_at=d.verified_at,
                expires_at=d.expires_at,
                cheapest_url=lst.original_url,
                product=build_product_summary(db, prod, viewer_id),
            )
        )
    return out


@router.get("/deals/pending", response_model=List[PendingObservationOut])
def list_pending_submissions(
    limit: int = Query(default=30, ge=1, le=100),
    db: Session = Depends(get_db),
):
    """Separate queue of community deal observations awaiting verification."""
    rows = db.scalars(
        select(PriceObservation)
        .join(Product, Product.id == PriceObservation.product_id)
        .where(
            PriceObservation.verification_status == "pending",
            Product.is_removed.is_(False),
        )
        .order_by(desc(PriceObservation.created_at))
        .limit(limit)
    ).all()

    out: List[PendingObservationOut] = []
    for obs in rows:
        prod = db.get(Product, obs.product_id)
        lst = db.get(ProductListing, obs.listing_id)
        if not prod or not lst:
            continue
        confs = (
            db.scalar(
                select(func.count(DealConfirmation.id)).where(
                    DealConfirmation.observation_id == obs.id
                )
            )
            or 0
        )
        out.append(
            PendingObservationOut(
                id=obs.id,
                product_id=prod.id,
                product_title=prod.title,
                product_image_url=prod.image_url,
                platform=obs.platform,
                price=obs.price,
                effective_price=obs.effective_price,
                currency=obs.currency,
                location=obs.location,
                verification_status=obs.verification_status,
                evidence_url=obs.evidence_url,
                confirmations_count=confs,
                observed_at=obs.observed_at,
                original_url=lst.original_url,
            )
        )
    return out


@router.post("/deals/submit", status_code=status.HTTP_201_CREATED)
def submit_deal_observation(
    payload: DealSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("deal_submit", limit=25, window_seconds=60)),
):
    """Submit a product listing and price observation for comparison and verification."""
    try:
        resolved = resolve_product_url(payload.url, resolve_dns=False)
    except UnsafeUrlError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    if payload.evidence_url:
        try:
            validate_product_url(payload.evidence_url, require_https=False, resolve_dns=False)
        except UnsafeUrlError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=f"Invalid evidence URL: {exc}") from exc

    platform_name = (payload.platform or "").strip() or resolved.platform.display_name

    # Resolve or match existing canonical Product (prevent duplicate products across services)
    product = db.get(Product, payload.product_id) if payload.product_id else None
    if payload.product_id and (not product or product.is_removed):
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Referenced product not found.")

    if not product:
        resolved_title = (
            (payload.title or "").strip()
            or extract_title_from_url_slug(resolved.original_url)
            or f"Shared {platform_name} Find"
        )
        dup = detect_duplicate_product(
            db,
            canonical_url=resolved.canonical_url,
            original_url=resolved.original_url,
            brand=payload.brand,
            title=resolved_title,
            variant=payload.variant,
        )
        if dup.exists and dup.product:
            product = dup.product
        else:
            cat_id = None
            if payload.category_slug:
                cat = db.scalar(select(Category).where(Category.slug == payload.category_slug))
                if cat:
                    cat_id = cat.id
            product = Product(
                title=resolved_title,
                brand=payload.brand.strip() if payload.brand else None,
                image_url=payload.image_url.strip() if payload.image_url else None,
                pack_size=payload.pack_size.strip() if payload.pack_size else None,
                variant=payload.variant.strip() if payload.variant else None,
                category_id=cat_id,
                created_by=current_user.id,
            )
            db.add(product)
            db.flush()

            db.add(
                ProductLink(
                    product_id=product.id,
                    url=resolved.original_url,
                    normalized_url=resolved.canonical_url,
                    canonical_url=resolved.canonical_url,
                    domain=resolved.domain,
                    store_id=resolved.platform.platform_id,
                    platform=platform_name,
                    is_primary=True,
                    is_suspicious=resolved.is_suspicious,
                    warning_reason=resolved.warning_reason,
                )
            )

    # Find or create ProductListing for this (product, platform)
    listing = db.scalar(
        select(ProductListing).where(
            ProductListing.product_id == product.id,
            ProductListing.platform == platform_name,
        )
    )
    if not listing:
        listing = ProductListing(
            product_id=product.id,
            platform=platform_name,
            platform_id=resolved.platform.platform_id,
            parent_platform=resolved.platform.parent_platform,
            service_type=resolved.platform.service_type,
            platform_product_id=resolved.platform_product_id,
            original_url=resolved.original_url,
            canonical_url=resolved.canonical_url,
            availability=payload.availability,
            location=payload.location.strip() if payload.location else None,
        )
        db.add(listing)
        db.flush()
    else:
        listing.original_url = resolved.original_url
        listing.canonical_url = resolved.canonical_url
        listing.availability = payload.availability
        if payload.location:
            listing.location = payload.location.strip()

    is_mod = current_user.role in {"admin", "moderator"} and payload.auto_verify_if_admin
    initial_status = "verified" if is_mod else "pending"

    obs = create_price_observation(
        db,
        product_id=product.id,
        listing=listing,
        user_id=current_user.id,
        price=payload.price,
        mrp=payload.mrp,
        delivery_fee=payload.delivery_fee,
        handling_fee=payload.handling_fee,
        currency=payload.currency,
        location=payload.location,
        source="admin_verified" if is_mod else "community",
        verification_method="moderator_entry" if is_mod else "manual_submission",
        evidence_url=payload.evidence_url,
        verification_status=initial_status,
    )

    deal = recalculate_deal_for_product(db, product.id) if initial_status == "verified" else None
    db.commit()

    return {
        "product_id": product.id,
        "listing_id": listing.id,
        "observation_id": obs.id,
        "verification_status": obs.verification_status,
        "deal_qualified": bool(deal and deal.status == "active"),
        "deal_id": deal.id if deal else None,
    }


@router.get("/products/{product_id}/compare")
def compare_product_across_stores(
    product_id: str,
    location: Optional[str] = Query(default=None, max_length=80),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return get_product_comparison(db, product, location=location)


@router.post("/deals/match-check")
def check_product_match(payload: MatchCheckRequest):
    return match_products(
        {
            "title": payload.title_a,
            "brand": payload.brand_a,
            "pack_size": payload.pack_size_a,
            "variant": payload.variant_a,
            "category": payload.category_a,
        },
        {
            "title": payload.title_b,
            "brand": payload.brand_b,
            "pack_size": payload.pack_size_b,
            "variant": payload.variant_b,
            "category": payload.category_b,
        },
    )


@router.post("/deals/observations/{obs_id}/confirm")
def confirm_observation_endpoint(
    obs_id: str,
    payload: DealConfirmRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    obs = db.get(PriceObservation, obs_id)
    if not obs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Observation not found.")
    try:
        updated_obs, count = confirm_price_observation(
            db,
            observation=obs,
            user_id=current_user.id,
            evidence_url=payload.evidence_url,
        )
        return {
            "observation_id": updated_obs.id,
            "verification_status": updated_obs.verification_status,
            "confirmations_count": count,
        }
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail=str(exc)) from exc


@router.post("/deals/{deal_id}/report", status_code=status.HTTP_201_CREATED)
def report_deal(
    deal_id: str,
    payload: DealReportRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    deal = db.get(VerifiedDeal, deal_id)
    if not deal:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Deal not found.")
    rep = DealReport(deal_id=deal.id, user_id=current_user.id, reason=payload.reason.strip())
    db.add(rep)
    db.commit()
    return {"id": rep.id, "deal_id": deal.id, "reported": True}


@router.post("/admin/deals/observations/{obs_id}/moderate")
def moderate_price_observation(
    obs_id: str,
    payload: DealModerateRequest,
    moderator: User = Depends(require_moderator),
    db: Session = Depends(get_db),
):
    obs = db.get(PriceObservation, obs_id)
    if not obs:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Observation not found.")

    obs.verification_status = payload.status
    deal = recalculate_deal_for_product(db, obs.product_id)
    db.commit()
    return {
        "observation_id": obs.id,
        "verification_status": obs.verification_status,
        "deal_status": deal.status if deal else None,
        "moderated_by": moderator.username,
    }


@router.post("/products/{product_id}/share-link")
def create_share_link(
    product_id: str,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    existing = db.scalar(select(SharedProduct).where(SharedProduct.product_id == product.id))
    if existing:
        return {"share_slug": existing.share_slug, "product_id": product.id}

    sp = SharedProduct(
        product_id=product.id,
        share_slug=secrets.token_urlsafe(6),
        shared_by=viewer.id if viewer else None,
    )
    db.add(sp)
    db.commit()
    return {"share_slug": sp.share_slug, "product_id": product.id}


@router.get("/share/{share_slug}")
def get_shared_product(
    share_slug: str,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    sp = db.scalar(select(SharedProduct).where(SharedProduct.share_slug == share_slug.strip()))
    if not sp:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shared deal link not found.")
    product = db.get(Product, sp.product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product unavailable.")

    deal = db.scalar(
        select(VerifiedDeal).where(VerifiedDeal.product_id == product.id, VerifiedDeal.status == "active")
    )
    return {
        "share_slug": sp.share_slug,
        "product": build_product_summary(db, product, viewer.id if viewer else None),
        "comparison": get_product_comparison(db, product),
        "active_deal_id": deal.id if deal else None,
        "savings_percentage": deal.savings_percentage if deal else None,
        "savings_amount": deal.savings_amount if deal else None,
    }
