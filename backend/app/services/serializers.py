from typing import Dict, List, Optional

from sqlalchemy import func, select
from sqlalchemy.orm import Session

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
    UserProfile,
)
from app.schemas.auth import AuthUserOut, UserProfileOut, UserPublicOut
from app.schemas.product import (
    CategoryOut,
    PriceReportOut,
    ProductDetailOut,
    ProductLinkOut,
    ProductSummaryOut,
)
from app.schemas.social import CommentOut, PostOut


def build_auth_user(user: User, profile: Optional[UserProfile]) -> AuthUserOut:
    return AuthUserOut(
        id=user.id,
        email=user.email,
        username=user.username,
        role=user.role,
        is_suspended=user.is_suspended,
        profile=UserProfileOut(
            display_name=profile.display_name if profile else user.username,
            bio=profile.bio if profile else None,
            avatar_url=profile.avatar_url if profile else None,
            location=profile.location if profile else None,
            is_private=profile.is_private if profile else False,
        ),
        created_at=user.created_at,
    )


def build_user_public(db: Session, user: User, viewer_id: Optional[str]) -> UserPublicOut:
    profile = db.get(UserProfile, user.id)
    followers_count = db.scalar(select(func.count(Follow.id)).where(Follow.following_id == user.id)) or 0
    following_count = db.scalar(select(func.count(Follow.id)).where(Follow.follower_id == user.id)) or 0
    is_following = False
    if viewer_id and viewer_id != user.id:
        is_following = (
            db.scalar(
                select(Follow.id).where(Follow.follower_id == viewer_id, Follow.following_id == user.id)
            )
            is not None
        )
    hide_location = bool(profile and profile.is_private and viewer_id != user.id)
    return UserPublicOut(
        id=user.id,
        username=user.username,
        role=user.role,
        display_name=profile.display_name if profile else user.username,
        bio=profile.bio if profile else None,
        avatar_url=profile.avatar_url if profile else None,
        location=None if hide_location else (profile.location if profile else None),
        is_private=profile.is_private if profile else False,
        followers_count=followers_count,
        following_count=following_count,
        is_following=is_following,
        created_at=user.created_at,
    )


def build_product_summary(
    db: Session, product: Product, viewer_id: Optional[str] = None
) -> ProductSummaryOut:
    category = db.get(Category, product.category_id) if product.category_id else None
    primary_link = db.scalar(
        select(ProductLink)
        .where(ProductLink.product_id == product.id, ProductLink.is_removed.is_(False))
        .order_by(ProductLink.is_primary.desc(), ProductLink.created_at.asc())
    )
    latest_price = db.scalar(
        select(PriceReport)
        .where(PriceReport.product_id == product.id, PriceReport.is_flagged.is_(False))
        .order_by(PriceReport.observed_at.desc(), PriceReport.created_at.desc())
    )
    contributor = db.get(User, product.created_by)
    contributor_profile = db.get(UserProfile, product.created_by)
    saves_count = db.scalar(select(func.count(SavedProduct.id)).where(SavedProduct.product_id == product.id)) or 0
    is_saved = False
    if viewer_id:
        is_saved = (
            db.scalar(
                select(SavedProduct.id).where(
                    SavedProduct.product_id == product.id, SavedProduct.user_id == viewer_id
                )
            )
            is not None
        )

    primary_post = db.scalar(
        select(Post)
        .where(Post.product_id == product.id, Post.is_removed.is_(False))
        .order_by(Post.created_at.asc())
    )
    likes_count = 0
    is_liked = False
    if primary_post:
        likes_count = db.scalar(select(func.count(PostLike.id)).where(PostLike.post_id == primary_post.id)) or 0
        if viewer_id:
            is_liked = (
                db.scalar(
                    select(PostLike.id).where(PostLike.post_id == primary_post.id, PostLike.user_id == viewer_id)
                )
                is not None
            )

    comments_count = (
        db.scalar(
            select(func.count(Comment.id)).where(
                Comment.product_id == product.id, Comment.is_removed.is_(False)
            )
        )
        or 0
    )

    tags = [t.strip() for t in (product.tags or "").split(",") if t.strip()]

    return ProductSummaryOut(
        id=product.id,
        title=product.title,
        brand=product.brand,
        description=product.description,
        image_url=product.image_url,
        tags=tags,
        category=CategoryOut(id=category.id, name=category.name, slug=category.slug, icon=category.icon)
        if category
        else None,
        primary_link=ProductLinkOut(
            id=primary_link.id,
            url=primary_link.url,
            domain=primary_link.domain,
            platform=primary_link.platform,
            is_primary=primary_link.is_primary,
            is_suspicious=primary_link.is_suspicious,
            warning_reason=primary_link.warning_reason,
        )
        if primary_link
        else None,
        latest_observed_price=latest_price.observed_price if latest_price else None,
        latest_currency=latest_price.currency if latest_price else None,
        latest_location_pin=(
            latest_price.location_pin
            if (latest_price and not latest_price.hide_location)
            else None
        ),
        contributor_id=product.created_by,
        contributor_username=contributor.username if contributor else "unknown",
        contributor_display_name=contributor_profile.display_name if contributor_profile else (contributor.username if contributor else "Unknown"),
        contributor_avatar_url=contributor_profile.avatar_url if contributor_profile else None,
        primary_post_id=primary_post.id if primary_post else None,
        likes_count=likes_count,
        comments_count=comments_count,
        is_liked=is_liked,
        saves_count=saves_count,
        is_saved=is_saved,
        created_at=product.created_at,
    )


def build_product_detail(
    db: Session, product: Product, viewer_id: Optional[str] = None
) -> ProductDetailOut:
    summary = build_product_summary(db, product, viewer_id)
    links = db.scalars(
        select(ProductLink)
        .where(ProductLink.product_id == product.id, ProductLink.is_removed.is_(False))
        .order_by(ProductLink.is_primary.desc(), ProductLink.created_at.asc())
    ).all()
    reports = db.scalars(
        select(PriceReport)
        .where(PriceReport.product_id == product.id, PriceReport.is_flagged.is_(False))
        .order_by(PriceReport.observed_at.desc(), PriceReport.created_at.desc())
    ).all()

    report_outs: List[PriceReportOut] = []
    for r in reports:
        u = db.get(User, r.user_id)
        report_outs.append(
            PriceReportOut(
                id=r.id,
                user_id=r.user_id,
                username=u.username if u else "unknown",
                observed_price=r.observed_price,
                currency=r.currency,
                store_name=r.store_name,
                location_pin=None if (r.hide_location and viewer_id != r.user_id) else r.location_pin,
                observed_at=r.observed_at,
                evidence_image_url=r.evidence_image_url,
                created_at=r.created_at,
            )
        )

    return ProductDetailOut(
        **summary.model_dump(),
        sku=product.sku,
        gtin=product.gtin,
        variant=product.variant,
        pack_size=product.pack_size,
        extracted_price=product.extracted_price,
        extracted_currency=product.extracted_currency,
        price_type=product.price_type,
        extraction_source=product.extraction_source,
        extraction_status=product.extraction_status,
        extraction_confidence=product.extraction_confidence,
        classification_method=product.classification_method,
        classification_confidence=product.classification_confidence,
        metadata_checked_at=product.metadata_checked_at,
        price_observed_at=product.price_observed_at,
        last_refresh_status=product.last_refresh_status,
        last_refresh_reason=product.last_refresh_reason,
        metadata_version=product.metadata_version,
        links=[
            ProductLinkOut(
                id=l.id,
                url=l.url,
                domain=l.domain,
                platform=l.platform,
                is_primary=l.is_primary,
                is_suspicious=l.is_suspicious,
                warning_reason=l.warning_reason,
            )
            for l in links
        ],
        price_reports=report_outs,
    )


def build_post_out(db: Session, post: Post, viewer_id: Optional[str] = None) -> PostOut:
    product = db.get(Product, post.product_id)
    author = db.get(User, post.user_id)
    author_profile = db.get(UserProfile, post.user_id)
    likes_count = db.scalar(select(func.count(PostLike.id)).where(PostLike.post_id == post.id)) or 0
    comments_count = (
        db.scalar(
            select(func.count(Comment.id)).where(Comment.post_id == post.id, Comment.is_removed.is_(False))
        )
        or 0
    )
    is_liked = False
    if viewer_id:
        is_liked = (
            db.scalar(select(PostLike.id).where(PostLike.post_id == post.id, PostLike.user_id == viewer_id))
            is not None
        )

    return PostOut(
        id=post.id,
        user_id=post.user_id,
        username=author.username if author else "unknown",
        display_name=author_profile.display_name if author_profile else (author.username if author else "Unknown"),
        avatar_url=author_profile.avatar_url if author_profile else None,
        caption=post.caption,
        observed_price=post.observed_price,
        currency=post.currency,
        location_pin=post.location_pin,
        price_observed_at=post.price_observed_at,
        likes_count=likes_count,
        comments_count=comments_count,
        is_liked=is_liked,
        product=build_product_summary(db, product, viewer_id),
        created_at=post.created_at,
    )


def build_comment_tree(db: Session, comments: List[Comment]) -> List[CommentOut]:
    nodes: Dict[str, CommentOut] = {}
    roots: List[CommentOut] = []

    for c in comments:
        user = db.get(User, c.user_id)
        profile = db.get(UserProfile, c.user_id)
        nodes[c.id] = CommentOut(
            id=c.id,
            user_id=c.user_id,
            username=user.username if user else "unknown",
            display_name=profile.display_name if profile else (user.username if user else "Unknown"),
            avatar_url=profile.avatar_url if profile else None,
            parent_id=c.parent_id,
            content=c.content,
            created_at=c.created_at,
            replies=[],
        )

    for c in comments:
        node = nodes[c.id]
        if c.parent_id and c.parent_id in nodes:
            nodes[c.parent_id].replies.append(node)
        else:
            roots.append(node)

    return roots
