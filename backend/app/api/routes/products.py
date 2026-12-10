from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user, rate_limit_action
from app.core.database import get_db
from app.core.url_safety import validate_and_analyze_url
from app.models import (
    Category,
    Comment,
    Follow,
    Post,
    PostLike,
    PriceReport,
    Product,
    ProductLink,
    SavedProduct,
    User,
)
from app.schemas.product import (
    CategoryOut,
    DuplicateCheckResponse,
    PriceReportCreate,
    PriceReportOut,
    ProductDetailOut,
    ProductSubmitRequest,
    ProductSummaryOut,
)
from app.schemas.social import CommentCreateRequest, CommentOut
from app.services.notifications import create_notification
from app.services.serializers import build_comment_tree, build_product_detail, build_product_summary

router = APIRouter(prefix="/products", tags=["Products"])


@router.get("/categories", response_model=List[CategoryOut])
def list_categories(db: Session = Depends(get_db)):
    cats = db.scalars(select(Category).order_by(Category.name.asc())).all()
    return [CategoryOut(id=c.id, name=c.name, slug=c.slug, icon=c.icon) for c in cats]


@router.get("/check-url", response_model=DuplicateCheckResponse)
def check_product_url(
    url: str = Query(..., min_length=4),
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    try:
        analyzed = validate_and_analyze_url(url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    existing_link = db.scalar(
        select(ProductLink)
        .join(Product, Product.id == ProductLink.product_id)
        .where(
            ProductLink.normalized_url == analyzed.normalized_url,
            ProductLink.is_removed.is_(False),
            Product.is_removed.is_(False),
        )
    )
    existing_product = None
    if existing_link:
        prod = db.get(Product, existing_link.product_id)
        if prod:
            existing_product = build_product_summary(db, prod, viewer.id if viewer else None)

    return DuplicateCheckResponse(
        exists=existing_product is not None,
        normalized_url=analyzed.normalized_url,
        domain=analyzed.domain,
        inferred_platform=analyzed.inferred_platform,
        is_suspicious=analyzed.is_suspicious,
        warning_reason=analyzed.warning_reason,
        existing_product=existing_product,
    )


@router.post("", response_model=ProductDetailOut, status_code=status.HTTP_201_CREATED)
def submit_product(
    payload: ProductSubmitRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("submit_product", limit=20, window_seconds=60)),
):
    try:
        analyzed = validate_and_analyze_url(payload.url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    if payload.image_url:
        try:
            validate_and_analyze_url(payload.image_url)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=f"Invalid image URL: {exc}",
            ) from exc

    # Duplicate URL detection
    existing_link = db.scalar(
        select(ProductLink)
        .join(Product, Product.id == ProductLink.product_id)
        .where(
            ProductLink.normalized_url == analyzed.normalized_url,
            ProductLink.is_removed.is_(False),
            Product.is_removed.is_(False),
        )
    )
    if existing_link:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "This product link has already been shared on GatherCart.",
                "existing_product_id": existing_link.product_id,
            },
        )

    category_id = None
    if payload.category_slug:
        cat = db.scalar(select(Category).where(Category.slug == payload.category_slug))
        if cat:
            category_id = cat.id

    platform_name = (payload.platform or "").strip() or analyzed.inferred_platform or "Other"

    product = Product(
        title=payload.title.strip(),
        brand=payload.brand.strip() if payload.brand else None,
        description=payload.description.strip() if payload.description else None,
        image_url=payload.image_url.strip() if payload.image_url else None,
        tags=payload.tags.strip() if payload.tags else None,
        category_id=category_id,
        created_by=current_user.id,
    )
    db.add(product)
    db.flush()

    link = ProductLink(
        product_id=product.id,
        url=analyzed.url,
        normalized_url=analyzed.normalized_url,
        domain=analyzed.domain,
        platform=platform_name,
        is_primary=True,
        is_suspicious=analyzed.is_suspicious,
        warning_reason=analyzed.warning_reason,
    )
    db.add(link)

    now = datetime.now(timezone.utc)
    if payload.observed_price is not None:
        price_report = PriceReport(
            product_id=product.id,
            user_id=current_user.id,
            observed_price=payload.observed_price,
            currency=payload.currency.upper(),
            store_name=platform_name,
            location_pin=payload.location_pin.strip() if payload.location_pin else None,
            observed_at=now,
        )
        db.add(price_report)

    if payload.share_to_feed:
        post = Post(
            user_id=current_user.id,
            product_id=product.id,
            caption=(payload.caption or payload.description or "").strip() or None,
            observed_price=payload.observed_price,
            currency=payload.currency.upper(),
            location_pin=payload.location_pin.strip() if payload.location_pin else None,
            price_observed_at=now if payload.observed_price is not None else None,
        )
        db.add(post)

    db.commit()
    db.refresh(product)
    return build_product_detail(db, product, current_user.id)


@router.get("", response_model=List[ProductSummaryOut])
def search_products(
    q: Optional[str] = Query(default=None, max_length=120),
    category: Optional[str] = Query(default=None, max_length=80),
    platform: Optional[str] = Query(default=None, max_length=80),
    following_only: bool = Query(default=False),
    sort: str = Query(default="recent", pattern=r"^(recent|popular)$"),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = select(Product).where(Product.is_removed.is_(False))

    if following_only:
        if not viewer:
            return []
        following_ids = select(Follow.following_id).where(Follow.follower_id == viewer.id)
        stmt = stmt.where(Product.created_by.in_(following_ids))

    if q:
        term = f"%{q.strip()}%"
        stmt = stmt.where(
            or_(
                Product.title.ilike(term),
                Product.brand.ilike(term),
                Product.description.ilike(term),
                Product.tags.ilike(term),
            )
        )

    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if cat:
            stmt = stmt.where(Product.category_id == cat.id)
        else:
            return []

    if platform:
        stmt = stmt.where(
            Product.id.in_(
                select(ProductLink.product_id).where(
                    ProductLink.platform.ilike(platform.strip()),
                    ProductLink.is_removed.is_(False),
                )
            )
        )

    if sort == "popular":
        save_counts = (
            select(SavedProduct.product_id, func.count(SavedProduct.id).label("save_cnt"))
            .group_by(SavedProduct.product_id)
            .subquery()
        )
        like_counts = (
            select(Post.product_id, func.count(PostLike.id).label("like_cnt"))
            .join(PostLike, PostLike.post_id == Post.id)
            .where(Post.is_removed.is_(False))
            .group_by(Post.product_id)
            .subquery()
        )
        stmt = (
            stmt.outerjoin(save_counts, Product.id == save_counts.c.product_id)
            .outerjoin(like_counts, Product.id == like_counts.c.product_id)
            .order_by(
                desc(func.coalesce(save_counts.c.save_cnt, 0) + func.coalesce(like_counts.c.like_cnt, 0)),
                desc(Product.created_at),
            )
        )
    else:
        stmt = stmt.order_by(desc(Product.created_at))

    products = db.scalars(stmt.offset(offset).limit(limit)).all()
    viewer_id = viewer.id if viewer else None
    return [build_product_summary(db, p, viewer_id) for p in products]


@router.get("/saved", response_model=List[ProductSummaryOut])
def get_saved_products(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    saved = db.scalars(
        select(Product)
        .join(SavedProduct, SavedProduct.product_id == Product.id)
        .where(SavedProduct.user_id == current_user.id, Product.is_removed.is_(False))
        .order_by(desc(SavedProduct.created_at))
    ).all()
    return [build_product_summary(db, p, current_user.id) for p in saved]


@router.get("/{product_id}", response_model=ProductDetailOut)
def get_product_detail(
    product_id: str,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    return build_product_detail(db, product, viewer.id if viewer else None)


@router.post("/{product_id}/save")
def toggle_save_product(
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    existing = db.scalar(
        select(SavedProduct).where(
            SavedProduct.user_id == current_user.id,
            SavedProduct.product_id == product_id,
        )
    )
    if existing:
        db.delete(existing)
        db.commit()
        saved = False
    else:
        db.add(SavedProduct(user_id=current_user.id, product_id=product_id))
        db.commit()
        saved = True

    count = db.scalar(select(func.count(SavedProduct.id)).where(SavedProduct.product_id == product_id)) or 0
    return {"saved": saved, "saves_count": count}


@router.post("/{product_id}/price-reports", response_model=PriceReportOut, status_code=status.HTTP_201_CREATED)
def add_price_report(
    product_id: str,
    payload: PriceReportCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("price_report", limit=20, window_seconds=60)),
):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    if payload.evidence_image_url:
        try:
            validate_and_analyze_url(payload.evidence_image_url)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    report = PriceReport(
        product_id=product_id,
        user_id=current_user.id,
        observed_price=payload.observed_price,
        currency=payload.currency.upper(),
        store_name=payload.store_name.strip() if payload.store_name else None,
        location_pin=payload.location_pin.strip() if payload.location_pin else None,
        hide_location=payload.hide_location,
        evidence_image_url=payload.evidence_image_url.strip() if payload.evidence_image_url else None,
        observed_at=payload.observed_at or datetime.now(timezone.utc),
    )
    db.add(report)
    db.commit()
    db.refresh(report)

    return PriceReportOut(
        id=report.id,
        user_id=report.user_id,
        username=current_user.username,
        observed_price=report.observed_price,
        currency=report.currency,
        store_name=report.store_name,
        location_pin=report.location_pin,
        observed_at=report.observed_at,
        evidence_image_url=report.evidence_image_url,
        created_at=report.created_at,
    )


@router.get("/{product_id}/outbound")
def get_safe_outbound_info(product_id: str, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    link = db.scalar(
        select(ProductLink)
        .where(ProductLink.product_id == product_id, ProductLink.is_removed.is_(False))
        .order_by(ProductLink.is_primary.desc(), ProductLink.created_at.asc())
    )
    if not link:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="No active product link available.")

    # Re-verify URL safety before returning outbound destination
    try:
        analyzed = validate_and_analyze_url(link.url)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Unsafe link blocked.") from exc

    return {
        "url": analyzed.url,
        "domain": analyzed.domain,
        "platform": link.platform,
        "is_suspicious": analyzed.is_suspicious or link.is_suspicious,
        "warning_reason": analyzed.warning_reason or link.warning_reason,
    }


@router.get("/{product_id}/comments", response_model=List[CommentOut])
def get_product_comments(product_id: str, db: Session = Depends(get_db)):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")
    comments = db.scalars(
        select(Comment)
        .where(Comment.product_id == product_id, Comment.is_removed.is_(False))
        .order_by(Comment.created_at.asc())
    ).all()
    return build_comment_tree(db, list(comments))


@router.post("/{product_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_product_comment(
    product_id: str,
    payload: CommentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("comment", limit=30, window_seconds=60)),
):
    product = db.get(Product, product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    primary_post = db.scalar(
        select(Post)
        .where(Post.product_id == product_id, Post.is_removed.is_(False))
        .order_by(Post.created_at.asc())
    )
    comment = Comment(
        post_id=primary_post.id if primary_post else None,
        product_id=product_id,
        user_id=current_user.id,
        parent_id=payload.parent_id,
        content=payload.content.strip(),
    )
    db.add(comment)
    create_notification(
        db,
        user_id=product.created_by,
        actor_id=current_user.id,
        notif_type="comment",
        title=f"@{current_user.username} commented on {product.title}",
        body=payload.content.strip()[:120],
        target_type="product",
        target_id=product.id,
    )
    db.commit()
    db.refresh(comment)
    return build_comment_tree(db, [comment])[0]
