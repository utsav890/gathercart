from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.product import ProductSummaryOut
from app.schemas.social import CommentOut


class CartAddItemRequest(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1, le=99)
    note: Optional[str] = Field(default=None, max_length=300)


class CartUpdateItemRequest(BaseModel):
    quantity: int = Field(ge=1, le=99)
    note: Optional[str] = Field(default=None, max_length=300)


class CartItemOut(BaseModel):
    id: str
    quantity: int
    note: Optional[str] = None
    platform: str
    product: ProductSummaryOut
    estimated_subtotal: Optional[Decimal] = None
    currency: Optional[str] = None
    created_at: datetime


class CartPlatformGroupOut(BaseModel):
    platform: str
    items: List[CartItemOut]
    estimated_subtotal: Optional[Decimal] = None
    currency: Optional[str] = None
    priced_items_count: int = 0
    unpriced_items_count: int = 0


class OrganizerCartOut(BaseModel):
    groups: List[CartPlatformGroupOut]
    total_items: int
    disclaimer: str = (
        "Organizer cart only — GatherCart does not sync with store carts. "
        "Complete checkout on each original store. Unknown fees are never shown as zero."
    )


class ShoppingListCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)


class ShoppingListInviteRequest(BaseModel):
    identifier: str = Field(min_length=2, max_length=255)  # username or email
    role: str = Field(default="editor", pattern=r"^(editor|viewer)$")


class ShoppingListAddItemRequest(BaseModel):
    product_id: str
    quantity: int = Field(default=1, ge=1, le=99)
    note: Optional[str] = Field(default=None, max_length=300)


class ShoppingListUpdateItemRequest(BaseModel):
    quantity: Optional[int] = Field(default=None, ge=1, le=99)
    is_completed: Optional[bool] = None
    note: Optional[str] = Field(default=None, max_length=300)
    expected_version: int = Field(ge=1)


class ShoppingListMemberOut(BaseModel):
    user_id: str
    username: str
    display_name: str
    role: str
    joined_at: datetime


class ShoppingListItemOut(BaseModel):
    id: str
    product: ProductSummaryOut
    added_by_id: str
    added_by_username: str
    quantity: int
    is_completed: bool
    completed_by_username: Optional[str] = None
    completed_at: Optional[datetime] = None
    note: Optional[str] = None
    version: int
    comments: List[CommentOut] = []
    created_at: datetime
    updated_at: datetime


class ShoppingListSummaryOut(BaseModel):
    id: str
    owner_id: str
    owner_username: str
    title: str
    description: Optional[str] = None
    share_code: str
    my_role: str
    members_count: int
    items_count: int
    completed_count: int
    created_at: datetime
    updated_at: datetime


class ShoppingListDetailOut(ShoppingListSummaryOut):
    members: List[ShoppingListMemberOut] = []
    items: List[ShoppingListItemOut] = []
