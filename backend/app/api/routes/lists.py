from datetime import datetime, timezone
import secrets
from typing import List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import (
    Comment,
    Product,
    ProductLink,
    ShoppingList,
    ShoppingListItem,
    ShoppingListMember,
    User,
    UserProfile,
)
from app.schemas.shopping import (
    ShoppingListAddItemRequest,
    ShoppingListCreateRequest,
    ShoppingListDetailOut,
    ShoppingListInviteRequest,
    ShoppingListItemOut,
    ShoppingListMemberOut,
    ShoppingListSummaryOut,
    ShoppingListUpdateItemRequest,
)
from app.schemas.social import CommentCreateRequest, CommentOut
from app.services.notifications import create_notification
from app.services.serializers import build_comment_tree, build_product_summary

router = APIRouter(prefix="/lists", tags=["Shared Shopping Lists"])


def _get_membership(db: Session, list_id: str, user_id: str) -> ShoppingListMember | None:
    return db.scalar(
        select(ShoppingListMember).where(
            ShoppingListMember.list_id == list_id, ShoppingListMember.user_id == user_id
        )
    )


def _require_list_member(db: Session, list_id: str, user_id: str) -> tuple[ShoppingList, ShoppingListMember]:
    slist = db.get(ShoppingList, list_id)
    if not slist:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Shopping list not found.")
    member = _get_membership(db, list_id, user_id)
    if not member:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="You do not have access to this shopping list.")
    return slist, member


def _build_list_summary(db: Session, slist: ShoppingList, my_role: str) -> ShoppingListSummaryOut:
    owner = db.get(User, slist.owner_id)
    members_count = (
        db.scalar(select(func.count(ShoppingListMember.id)).where(ShoppingListMember.list_id == slist.id))
        or 0
    )
    items_count = (
        db.scalar(select(func.count(ShoppingListItem.id)).where(ShoppingListItem.list_id == slist.id))
        or 0
    )
    completed_count = (
        db.scalar(
            select(func.count(ShoppingListItem.id)).where(
                ShoppingListItem.list_id == slist.id, ShoppingListItem.is_completed.is_(True)
            )
        )
        or 0
    )
    return ShoppingListSummaryOut(
        id=slist.id,
        owner_id=slist.owner_id,
        owner_username=owner.username if owner else "unknown",
        title=slist.title,
        description=slist.description,
        share_code=slist.share_code,
        my_role=my_role,
        members_count=members_count,
        items_count=items_count,
        completed_count=completed_count,
        created_at=slist.created_at,
        updated_at=slist.updated_at,
    )


def _build_list_item_out(db: Session, item: ShoppingListItem, viewer_id: str) -> ShoppingListItemOut:
    product = db.get(Product, item.product_id)
    adder = db.get(User, item.added_by)
    completer = db.get(User, item.completed_by) if item.completed_by else None
    comments = db.scalars(
        select(Comment)
        .where(Comment.shopping_list_item_id == item.id, Comment.is_removed.is_(False))
        .order_by(Comment.created_at.asc())
    ).all()
    return ShoppingListItemOut(
        id=item.id,
        product=build_product_summary(db, product, viewer_id),
        added_by_id=item.added_by,
        added_by_username=adder.username if adder else "unknown",
        quantity=item.quantity,
        is_completed=item.is_completed,
        completed_by_username=completer.username if completer else None,
        completed_at=item.completed_at,
        note=item.note,
        version=item.version,
        comments=build_comment_tree(db, list(comments)),
        created_at=item.created_at,
        updated_at=item.updated_at,
    )


@router.get("", response_model=List[ShoppingListSummaryOut])
def get_my_lists(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    memberships = db.scalars(
        select(ShoppingListMember).where(ShoppingListMember.user_id == current_user.id)
    ).all()
    out: List[ShoppingListSummaryOut] = []
    for m in memberships:
        slist = db.get(ShoppingList, m.list_id)
        if slist and not slist.is_archived:
            out.append(_build_list_summary(db, slist, m.role))
    out.sort(key=lambda x: x.updated_at, reverse=True)
    return out


@router.post("", response_model=ShoppingListDetailOut, status_code=status.HTTP_201_CREATED)
def create_shopping_list(
    payload: ShoppingListCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist = ShoppingList(
        owner_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        share_code=secrets.token_urlsafe(6),
    )
    db.add(slist)
    db.flush()
    db.add(ShoppingListMember(list_id=slist.id, user_id=current_user.id, role="owner"))
    db.commit()
    db.refresh(slist)
    return get_shopping_list_detail(slist.id, current_user, db)


@router.post("/join/{share_code}", response_model=ShoppingListDetailOut)
def join_list_by_code(
    share_code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist = db.scalar(select(ShoppingList).where(ShoppingList.share_code == share_code.strip()))
    if not slist or slist.is_archived:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Invalid or expired share code.")

    existing = _get_membership(db, slist.id, current_user.id)
    if not existing:
        db.add(ShoppingListMember(list_id=slist.id, user_id=current_user.id, role="editor"))
        create_notification(
            db,
            user_id=slist.owner_id,
            actor_id=current_user.id,
            notif_type="list_update",
            title=f"@{current_user.username} joined '{slist.title}'",
            target_type="shopping_list",
            target_id=slist.id,
        )
        db.commit()
    return get_shopping_list_detail(slist.id, current_user, db)


@router.get("/{list_id}", response_model=ShoppingListDetailOut)
def get_shopping_list_detail(
    list_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist, member = _require_list_member(db, list_id, current_user.id)
    summary = _build_list_summary(db, slist, member.role)

    members_rows = db.scalars(
        select(ShoppingListMember).where(ShoppingListMember.list_id == slist.id)
    ).all()
    members: List[ShoppingListMemberOut] = []
    for m in members_rows:
        u = db.get(User, m.user_id)
        p = db.get(UserProfile, m.user_id)
        if u:
            members.append(
                ShoppingListMemberOut(
                    user_id=u.id,
                    username=u.username,
                    display_name=p.display_name if p else u.username,
                    role=m.role,
                    joined_at=m.created_at,
                )
            )

    item_rows = db.scalars(
        select(ShoppingListItem)
        .join(Product, Product.id == ShoppingListItem.product_id)
        .where(ShoppingListItem.list_id == slist.id, Product.is_removed.is_(False))
        .order_by(ShoppingListItem.is_completed.asc(), desc(ShoppingListItem.created_at))
    ).all()

    items = [_build_list_item_out(db, it, current_user.id) for it in item_rows]
    return ShoppingListDetailOut(**summary.model_dump(), members=members, items=items)


@router.post("/{list_id}/invite", response_model=ShoppingListMemberOut, status_code=status.HTTP_201_CREATED)
def invite_collaborator(
    list_id: str,
    payload: ShoppingListInviteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist, member = _require_list_member(db, list_id, current_user.id)
    if member.role != "owner":
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the list owner can invite collaborators.")

    ident = payload.identifier.strip()
    target = db.scalar(select(User).where(or_(User.username.ilike(ident), User.email == ident.lower())))
    if not target or not target.is_active:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found.")

    existing = _get_membership(db, slist.id, target.id)
    if existing:
        existing.role = payload.role
        db.commit()
        target_member = existing
    else:
        target_member = ShoppingListMember(list_id=slist.id, user_id=target.id, role=payload.role)
        db.add(target_member)
        create_notification(
            db,
            user_id=target.id,
            actor_id=current_user.id,
            notif_type="list_invite",
            title=f"@{current_user.username} invited you to '{slist.title}'",
            target_type="shopping_list",
            target_id=slist.id,
        )
        db.commit()
        db.refresh(target_member)

    profile = db.get(UserProfile, target.id)
    return ShoppingListMemberOut(
        user_id=target.id,
        username=target.username,
        display_name=profile.display_name if profile else target.username,
        role=target_member.role,
        joined_at=target_member.created_at,
    )


@router.post("/{list_id}/items", response_model=ShoppingListItemOut, status_code=status.HTTP_201_CREATED)
def add_list_item(
    list_id: str,
    payload: ShoppingListAddItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist, member = _require_list_member(db, list_id, current_user.id)
    if member.role not in {"owner", "editor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot add items.")

    product = db.get(Product, payload.product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    primary_link = db.scalar(
        select(ProductLink)
        .where(ProductLink.product_id == product.id, ProductLink.is_removed.is_(False))
        .order_by(ProductLink.is_primary.desc())
    )

    item = ShoppingListItem(
        list_id=slist.id,
        product_id=product.id,
        product_link_id=primary_link.id if primary_link else None,
        added_by=current_user.id,
        quantity=payload.quantity,
        note=payload.note.strip() if payload.note else None,
        version=1,
    )
    db.add(item)
    slist.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _build_list_item_out(db, item, current_user.id)


@router.patch("/{list_id}/items/{item_id}", response_model=ShoppingListItemOut)
def update_list_item(
    list_id: str,
    item_id: str,
    payload: ShoppingListUpdateItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist, member = _require_list_member(db, list_id, current_user.id)
    if member.role not in {"owner", "editor"}:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Viewers cannot modify items.")

    item = db.get(ShoppingListItem, item_id)
    if not item or item.list_id != slist.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List item not found.")

    # Optimistic concurrency control
    if item.version != payload.expected_version:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail={
                "message": "This item was updated by a collaborator. Please refresh and try again.",
                "current_version": item.version,
            },
        )

    if payload.quantity is not None:
        item.quantity = payload.quantity
    if payload.note is not None:
        item.note = payload.note.strip() or None
    if payload.is_completed is not None:
        item.is_completed = payload.is_completed
        if payload.is_completed:
            item.completed_by = current_user.id
            item.completed_at = datetime.now(timezone.utc)
        else:
            item.completed_by = None
            item.completed_at = None

    item.version += 1
    slist.updated_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(item)
    return _build_list_item_out(db, item, current_user.id)


@router.delete("/{list_id}/items/{item_id}")
def remove_list_item(
    list_id: str,
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist, member = _require_list_member(db, list_id, current_user.id)
    item = db.get(ShoppingListItem, item_id)
    if not item or item.list_id != slist.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List item not found.")

    can_remove = member.role == "owner" or (member.role == "editor" and item.added_by == current_user.id)
    if not can_remove:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only the list owner or the member who added this item can remove it.",
        )

    db.delete(item)
    db.commit()
    return {"removed": True}


@router.post("/{list_id}/items/{item_id}/comments", response_model=CommentOut, status_code=status.HTTP_201_CREATED)
def comment_on_list_item(
    list_id: str,
    item_id: str,
    payload: CommentCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    slist, _ = _require_list_member(db, list_id, current_user.id)
    item = db.get(ShoppingListItem, item_id)
    if not item or item.list_id != slist.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="List item not found.")

    comment = Comment(
        shopping_list_item_id=item.id,
        product_id=item.product_id,
        user_id=current_user.id,
        content=payload.content.strip(),
    )
    db.add(comment)
    create_notification(
        db,
        user_id=item.added_by,
        actor_id=current_user.id,
        notif_type="comment",
        title=f"@{current_user.username} commented on an item in '{slist.title}'",
        body=payload.content.strip()[:120],
        target_type="shopping_list",
        target_id=slist.id,
    )
    db.commit()
    db.refresh(comment)
    return build_comment_tree(db, [comment])[0]
