import secrets
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import desc, func, or_, select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, get_optional_user
from app.core.database import get_db
from app.core.url_safety import validate_and_analyze_url
from app.models import (
    Collection,
    CollectionItem,
    CollectionSave,
    Product,
    User,
    UserProfile,
)
from app.schemas.collection import (
    CollectionAddItemRequest,
    CollectionCreateRequest,
    CollectionDetailOut,
    CollectionItemOut,
    CollectionOut,
    CollectionUpdateRequest,
)
from app.services.serializers import build_product_summary

router = APIRouter(prefix="/collections", tags=["Collections"])


def _build_collection_out(
    db: Session, col: Collection, viewer_id: Optional[str]
) -> CollectionOut:
    owner = db.get(User, col.owner_id)
    owner_profile = db.get(UserProfile, col.owner_id)
    items_count = (
        db.scalar(
            select(func.count(CollectionItem.id))
            .join(Product, Product.id == CollectionItem.product_id)
            .where(CollectionItem.collection_id == col.id, Product.is_removed.is_(False))
        )
        or 0
    )
    saves_count = (
        db.scalar(select(func.count(CollectionSave.id)).where(CollectionSave.collection_id == col.id))
        or 0
    )
    is_saved = False
    if viewer_id:
        is_saved = (
            db.scalar(
                select(CollectionSave.id).where(
                    CollectionSave.collection_id == col.id,
                    CollectionSave.user_id == viewer_id,
                )
            )
            is not None
        )
    return CollectionOut(
        id=col.id,
        owner_id=col.owner_id,
        owner_username=owner.username if owner else "unknown",
        owner_display_name=owner_profile.display_name if owner_profile else (owner.username if owner else "Unknown"),
        title=col.title,
        description=col.description,
        cover_image_url=col.cover_image_url,
        is_public=col.is_public,
        share_slug=col.share_slug,
        items_count=items_count,
        saves_count=saves_count,
        is_saved=is_saved,
        created_at=col.created_at,
        updated_at=col.updated_at,
    )


@router.get("", response_model=List[CollectionOut])
def list_collections(
    scope: str = Query(default="all", pattern=r"^(all|mine|saved)$"),
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    stmt = select(Collection)
    if scope == "mine":
        if not viewer:
            return []
        stmt = stmt.where(Collection.owner_id == viewer.id)
    elif scope == "saved":
        if not viewer:
            return []
        stmt = stmt.join(CollectionSave, CollectionSave.collection_id == Collection.id).where(
            CollectionSave.user_id == viewer.id,
            or_(Collection.is_public.is_(True), Collection.owner_id == viewer.id),
        )
    else:
        if viewer:
            stmt = stmt.where(or_(Collection.is_public.is_(True), Collection.owner_id == viewer.id))
        else:
            stmt = stmt.where(Collection.is_public.is_(True))

    cols = db.scalars(stmt.order_by(desc(Collection.updated_at)).limit(50)).all()
    viewer_id = viewer.id if viewer else None
    return [_build_collection_out(db, c, viewer_id) for c in cols]


@router.post("", response_model=CollectionOut, status_code=status.HTTP_201_CREATED)
def create_collection(
    payload: CollectionCreateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    if payload.cover_image_url:
        try:
            validate_and_analyze_url(payload.cover_image_url)
        except ValueError as exc:
            raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc

    col = Collection(
        owner_id=current_user.id,
        title=payload.title.strip(),
        description=payload.description.strip() if payload.description else None,
        cover_image_url=payload.cover_image_url.strip() if payload.cover_image_url else None,
        is_public=payload.is_public,
        share_slug=secrets.token_urlsafe(8),
    )
    db.add(col)
    db.commit()
    db.refresh(col)
    return _build_collection_out(db, col, current_user.id)


@router.get("/{collection_id}", response_model=CollectionDetailOut)
def get_collection_detail(
    collection_id: str,
    viewer: Optional[User] = Depends(get_optional_user),
    db: Session = Depends(get_db),
):
    col = db.scalar(
        select(Collection).where(or_(Collection.id == collection_id, Collection.share_slug == collection_id))
    )
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")

    if not col.is_public and (not viewer or viewer.id != col.owner_id):
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="This collection is private.")

    summary = _build_collection_out(db, col, viewer.id if viewer else None)
    entries = db.scalars(
        select(CollectionItem)
        .join(Product, Product.id == CollectionItem.product_id)
        .where(CollectionItem.collection_id == col.id, Product.is_removed.is_(False))
        .order_by(desc(CollectionItem.created_at))
    ).all()

    items: List[CollectionItemOut] = []
    for entry in entries:
        prod = db.get(Product, entry.product_id)
        adder = db.get(User, entry.added_by)
        if prod:
            items.append(
                CollectionItemOut(
                    id=entry.id,
                    note=entry.note,
                    added_by_username=adder.username if adder else "unknown",
                    product=build_product_summary(db, prod, viewer.id if viewer else None),
                    created_at=entry.created_at,
                )
            )

    return CollectionDetailOut(**summary.model_dump(), items=items)


@router.patch("/{collection_id}", response_model=CollectionOut)
def update_collection(
    collection_id: str,
    payload: CollectionUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    if col.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the owner can edit this collection.")

    if payload.title is not None:
        col.title = payload.title.strip()
    if payload.description is not None:
        col.description = payload.description.strip() or None
    if payload.cover_image_url is not None:
        if payload.cover_image_url.strip():
            try:
                validate_and_analyze_url(payload.cover_image_url)
            except ValueError as exc:
                raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
            col.cover_image_url = payload.cover_image_url.strip()
        else:
            col.cover_image_url = None
    if payload.is_public is not None:
        col.is_public = payload.is_public

    db.commit()
    db.refresh(col)
    return _build_collection_out(db, col, current_user.id)


@router.post("/{collection_id}/items", status_code=status.HTTP_201_CREATED)
def add_item_to_collection(
    collection_id: str,
    payload: CollectionAddItemRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    if col.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the owner can add items.")

    product = db.get(Product, payload.product_id)
    if not product or product.is_removed:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Product not found.")

    existing = db.scalar(
        select(CollectionItem).where(
            CollectionItem.collection_id == col.id, CollectionItem.product_id == product.id
        )
    )
    if existing:
        existing.note = payload.note.strip() if payload.note else existing.note
        db.commit()
        return {"id": existing.id, "added": False, "message": "Product already in collection."}

    entry = CollectionItem(
        collection_id=col.id,
        product_id=product.id,
        added_by=current_user.id,
        note=payload.note.strip() if payload.note else None,
    )
    db.add(entry)
    db.commit()
    db.refresh(entry)
    return {"id": entry.id, "added": True}


@router.delete("/{collection_id}/items/{product_id}")
def remove_item_from_collection(
    collection_id: str,
    product_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    if col.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only the owner can remove items.")

    entry = db.scalar(
        select(CollectionItem).where(
            CollectionItem.collection_id == col.id, CollectionItem.product_id == product_id
        )
    )
    if not entry:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Item not in collection.")

    db.delete(entry)
    db.commit()
    return {"removed": True}


@router.post("/{collection_id}/save")
def toggle_save_collection(
    collection_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    col = db.get(Collection, collection_id)
    if not col:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Collection not found.")
    if not col.is_public and col.owner_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Cannot save private collection.")

    existing = db.scalar(
        select(CollectionSave).where(
            CollectionSave.collection_id == col.id, CollectionSave.user_id == current_user.id
        )
    )
    if existing:
        db.delete(existing)
        saved = False
    else:
        db.add(CollectionSave(collection_id=col.id, user_id=current_user.id))
        saved = True
    db.commit()
    saves_count = db.scalar(select(func.count(CollectionSave.id)).where(CollectionSave.collection_id == col.id)) or 0
    return {"saved": saved, "saves_count": saves_count}
