from collections import defaultdict
from decimal import Decimal
import secrets
from typing import Dict, List

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.core.database import get_db
from app.models import (
    OrganizerCartItem,
    Product,
    ProductLink,
    ShoppingList,
    ShoppingListItem,
    ShoppingListMember,
    User,
)
from app.schemas.shopping import (
    CartAddItemRequest,
    CartItemOut,
    CartPlatformGroupOut,
    CartUpdateItemRequest,
    OrganizerCartOut,
    ShoppingListCreateRequest,
    ShoppingListSummaryOut,
)
from app.services.serializers import build_product_summary

router = APIRouter(prefix="/cart", tags=["Organizer Cart"])


def _build_cart_response(db: Session, user_id: str) -> OrganizerCartOut:
    rows = db.scalars(
        select(OrganizerCartItem)
        .join(Product, Product.id == OrganizerCartItem.product_id)
        .where(OrganizerCartItem.user_id == user_id, Product.is_removed.is_(False))
        .order_by(OrganizerCartItem.created_at.desc())
    ).all()

    grouped: Dict[str, List[CartItemOut]] = defaultdict(list)
    total_items = 0

    for row in rows:
        product = db.get(Product, row.product_id)
        if not product:
            continue
        summary = build_product_summary(db, product, user_id)
        platform = summary.primary_link.platform if summary.primary_link else "Other stores"
        if not platform or platform.lower() == "other":
            platform = "Other stores"

        subtotal = None
        currency = None
        if summary.latest_observed_price is not None:
            subtotal = summary.latest_observed_price * Decimal(row.quantity)
            currency = summary.latest_currency

        total_items += row.quantity
        grouped[platform].append(
            CartItemOut(
                id=row.id,
                quantity=row.quantity,
                note=row.note,
                platform=platform,
                product=summary,
                estimated_subtotal=subtotal,
                currency=currency,
                created_at=row.created_at,
            )
        )

    groups: List[CartPlatformGroupOut] = []
    # Keep "Other stores" at the end
    sorted_platforms = sorted(grouped.keys(), key=lambda p: (p == "Other stores", p.lower()))
    for platform in sorted_platforms:
        items = grouped[platform]
        priced = [i for i in items if i.estimated_subtotal is not None]
        unpriced_count = len(items) - len(priced)
        currencies = {i.currency for i in priced if i.currency}
        group_subtotal = None
        group_currency = None
        if priced and len(currencies) == 1:
            group_subtotal = sum((i.estimated_subtotal for i in priced if i.estimated_subtotal is not None), Decimal("0.00"))
            group_currency = next(iter(currencies))

        groups.append(
            CartPlatformGroupOut(
                platform=platform,
                items=items,
                estimated_subtotal=group_subtotal,
                currency=group_currency,
                priced_items_count=len(priced),
                unpriced_items_count=unpriced_count,
            )
        )

    return OrganizerCartOut(groups=groups, total_items=total_items)


@router.get("", response_model=OrganizerCartOut)
def get_cart(current_user: User = Depends(get_current_user), db: Session = Depends(get_db)):
    return _build_cart_response(db, current_user.id)


@router.post("/items", response_model=OrganizerCartOut, status_code=status.HTTP_201_CREATED)
def add_to_cart(
    payload: CartAddItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    product = db.get(Product, payload.product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    primary_link = db.scalar(
        select(ProductLink)
        .where(ProductLink.product_id == product.id, ProductLink.is_removed.is_(False))
        .order_by(ProductLink.is_primary.desc())
    )

    existing = db.scalar(
        select(OrganizerCartItem).where(
            OrganizerCartItem.user_id == current_user.id,
            OrganizerCartItem.product_id == product.id,
        )
    )
    if existing:
        existing.quantity = min(99, existing.quantity + payload.quantity)
        if payload.note is not None:
            existing.note = payload.note.strip() or None
    else:
        db.add(
            OrganizerCartItem(
                user_id=current_user.id,
                product_id=product.id,
                product_link_id=primary_link.id if primary_link else None,
                quantity=payload.quantity,
                note=payload.note.strip() if payload.note else None,
            )
        )
    db.commit()
    return _build_cart_response(db, current_user.id)


@router.patch("/items/{item_id}", response_model=OrganizerCartOut)
def update_cart_item(
    item_id: str,
    payload: CartUpdateItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(OrganizerCartItem, item_id)
    if not item or item.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    item.quantity = payload.quantity
    if payload.note is not None:
        item.note = payload.note.strip() or None
    db.commit()
    return _build_cart_response(db, current_user.id)


@router.delete("/items/{item_id}", response_model=OrganizerCartOut)
def remove_cart_item(
    item_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    item = db.get(OrganizerCartItem, item_id)
    if not item or item.user_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Cart item not found.")

    db.delete(item)
    db.commit()
    return _build_cart_response(db, current_user.id)


@router.post("/convert-to-list", response_model=ShoppingListSummaryOut, status_code=status.HTTP_201_CREATED)
def convert_cart_to_shared_list(
    payload: ShoppingListCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    cart_items = db.scalars(
        select(OrganizerCartItem).where(OrganizerCartItem.user_id == current_user.id)
    ).all()
    if not cart_items:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Your organizer cart is empty.")

    slist = ShoppingList(
        owner_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        share_code=secrets.token_urlsafe(6),
    )
    db.add(slist)
    db.flush()

    db.add(ShoppingListMember(list_id=slist.id, user_id=current_user.id, role="owner"))
    for ci in cart_items:
        db.add(
            ShoppingListItem(
                list_id=slist.id,
                product_id=ci.product_id,
                product_link_id=ci.product_link_id,
                added_by=current_user.id,
                quantity=ci.quantity,
                note=ci.note,
            )
        )
    db.commit()
    db.refresh(slist)

    return ShoppingListSummaryOut(
        id=slist.id,
        owner_id=slist.owner_id,
        owner_username=current_user.username,
        title=slist.title,
        description=slist.description,
        share_code=slist.share_code,
        my_role="owner",
        members_count=1,
        items_count=len(cart_items),
        completed_count=0,
        created_at=slist.created_at,
        updated_at=slist.updated_at,
    )
