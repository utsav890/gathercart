from datetime import datetime, timezone
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user, rate_limit_action
from app.core.database import get_db
from app.models import (
    Category,
    Comment,
    Follow,
    Notification,
    Post,
    PostLike,
    Product,
    ProductLink,
    User,
)
from app.schemas.auth import UserPublicOut
from app.schemas.social import (
    CommentCreateRequest,
    CommentOut,
    NotificationOut,
    PostCreateRequest,
    PostOut,
)
from app.services.notifications import create_notification
from app.services.serializers import (
    build_comment_tree,
    build_post_out,
    build_user_public,
)

router = APIRouter(tags=["Social & Feed"])


@router.get("/feed", response_model=List[PostOut])
def get_feed(
    filter_by: str = Query(default="recent", pattern=r"^(recent|popular|following)$"),
    category: Optional[str] = Query(default=None, max_length=80),
    platform: Optional[str] = Query(default=None, max_length=80),
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0),
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = (
        select(Post)
        .join(Product, Product.id == Post.product_id)
        .where(Post.is_removed.is_(False), Product.is_removed.is_(False))
    )

    if filter_by == "following":
        if not viewer:
            return []
        following_ids = select(Follow.following_id).where(Follow.follower_id == viewer.id)
        stmt = stmt.where(Post.user_id.in_(following_ids))

    if category:
        cat = db.scalar(select(Category).where(Category.slug == category))
        if not cat:
            return []
        stmt = stmt.where(Product.category_id == cat.id)

    if platform:
        stmt = stmt.where(
            Product.id.in_(
                select(ProductLink.product_id).where(
                    ProductLink.platform.ilike(platform.strip()),
                    ProductLink.is_removed.is_(False),
                )
            )
        )

    if filter_by == "popular":
        like_counts = (
            select(PostLike.post_id, func.count(PostLike.id).label("cnt"))
            .group_by(PostLike.post_id)
            .subquery()
        )
        stmt = stmt.outerjoin(like_counts, Post.id == like_counts.c.post_id).order_by(
            desc(func.coalesce(like_counts.c.cnt, 0)), desc(Post.created_at)
        )
    else:
        stmt = stmt.order_by(desc(Post.created_at))

    posts = db.scalars(stmt.offset(offset).limit(limit)).all()
    viewer_id = viewer.id if viewer else None
    return [build_post_out(db, p, viewer_id) for p in posts]


@router.post("/posts", response_model=PostOut, status_code=status.HTTP_201_CREATED)
def create_post(
    payload: PostCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("create_post", limit=20, window_seconds=60)),
):
    product = db.get(Product, payload.product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    post = Post(
        user_id=current_user.id,
        product_id=product.id,
        caption=payload.caption.strip() if payload.caption else None,
        observed_price=payload.observed_price,
        currency=payload.currency.upper(),
        location_pin=payload.location_pin.strip() if payload.location_pin else None,
        price_observed_at=datetime.now(timezone.utc) if payload.observed_price is not None else None,
    )
    db.add(post)
    db.commit()
    db.refresh(post)
    return build_post_out(db, post, current_user.id)


@router.post("/posts/{post_id}/like")
def toggle_like_post(
    post_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    post = db.get(Post, post_id)
    if not post or post.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    existing = db.scalar(
        select(PostLike).where(PostLike.post_id == post_id, PostLike.user_id == current_user.id)
    )
    if existing:
        db.delete(existing)
        liked = False
    else:
        db.add(PostLike(post_id=post_id, user_id=current_user.id))
        liked = True
        create_notification(
            db,
            user_id=post.user_id,
            actor_id=current_user.id,
            notif_type="like",
            title=f"@{current_user.username} liked your find",
            target_type="post",
            target_id=post.id,
        )

    db.commit()
    count = db.scalar(select(func.count(PostLike.id)).where(PostLike.post_id == post_id)) or 0
    return {"liked": liked, "likes_count": count}


@router.get("/posts/{post_id}/comments", response_model=List[CommentOut])
def get_post_comments(post_id: str, db: Session = Depends(get_db)):
    post = db.get(Post, post_id)
    if not post or post.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    comments = db.scalars(
        select(Comment)
        .where(Comment.post_id == post_id, Comment.is_removed.is_(False))
        .order_by(Comment.created_at.asc())
    ).all()
    return build_comment_tree(db, list(comments))


@router.post("/posts/{post_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def add_post_comment(
    post_id: str,
    payload: CommentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
    _: None = Depends(rate_limit_action("comment", limit=30, window_seconds=60)),
):
    post = db.get(Post, post_id)
    if not post or post.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Post not found.")

    if payload.parent_id:
        parent = db.get(Comment, payload.parent_id)
        if not parent or parent.post_id != post_id or parent.is_removed:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Parent comment not found.")

    comment = Comment(
        post_id=post_id,
        product_id=post.product_id,
        user_id=current_user.id,
        parent_id=payload.parent_id,
        content=payload.content.strip(),
    )
    db.add(comment)
    create_notification(
        db,
        user_id=post.user_id,
        actor_id=current_user.id,
        notif_type="comment",
        title=f"@{current_user.username} commented on your find",
        body=payload.content.strip()[:120],
        target_type="post",
        target_id=post.id,
    )
    db.commit()
    db.refresh(comment)
    return build_comment_tree(db, [comment])[0]


@router.get("/users/{username}", response_model=UserPublicOut)
def get_user_profile(
    username: str,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username.ilike(username.strip())))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")
    return build_user_public(db, user, viewer.id if viewer else None)


@router.get("/users/{username}/posts", response_model=List[PostOut])
def get_user_posts(
    username: str,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    user = db.scalar(select(User).where(User.username.ilike(username.strip())))
    if not user or not user.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    posts = db.scalars(
        select(Post)
        .join(Product, Product.id == Post.product_id)
        .where(Post.user_id == user.id, Post.is_removed.is_(False), Product.is_removed.is_(False))
        .order_by(desc(Post.created_at))
        .limit(50)
    ).all()
    return [build_post_out(db, p, viewer.id if viewer else None) for p in posts]


@router.post("/users/{user_id}/follow")
def toggle_follow(
    user_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if user_id == current_user.id:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="You cannot follow yourself.")

    target = db.get(User, user_id)
    if not target or not target.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    existing = db.scalar(
        select(Follow).where(Follow.follower_id == current_user.id, Follow.following_id == user_id)
    )
    if existing:
        db.delete(existing)
        following = False
    else:
        db.add(Follow(follower_id=current_user.id, following_id=user_id))
        following = True
        create_notification(
            db,
            user_id=user_id,
            actor_id=current_user.id,
            notif_type="follow",
            title=f"@{current_user.username} started following you",
            target_type="user",
            target_id=current_user.id,
        )

    db.commit()
    followers_count = db.scalar(select(func.count(Follow.id)).where(Follow.following_id == user_id)) or 0
    return {"following": following, "followers_count": followers_count}


@router.get("/notifications", response_model=List[NotificationOut])
def list_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notifs = db.scalars(
        select(Notification)
        .where(Notification.user_id == current_user.id)
        .order_by(desc(Notification.created_at))
        .limit(50)
    ).all()
    out: List[NotificationOut] = []
    for n in notifs:
        actor = db.get(User, n.actor_id) if n.actor_id else None
        out.append(
            NotificationOut(
                id=n.id,
                type=n.type,
                title=n.title,
                body=n.body,
                actor_username=actor.username if actor else None,
                target_type=n.target_type,
                target_id=n.target_id,
                is_read=n.is_read,
                created_at=n.created_at,
            )
        )
    return out


@router.post("/notifications/{notif_id}/read")
def mark_notification_read(
    notif_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notif = db.get(Notification, notif_id)
    if not notif or notif.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Notification not found.")
    notif.is_read = True
    db.commit()
    return {"id": notif.id, "is_read": True}


@router.post("/notifications/read-all")
def mark_all_notifications_read(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    notifs = db.scalars(
        select(Notification).where(Notification.user_id == current_user.id, Notification.is_read.is_(False))
    ).all()
    for n in notifs:
        n.is_read = True
    db.commit()
    return {"marked_read": len(notifs)}
