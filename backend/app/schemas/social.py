from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.product import ProductSummaryOut


class PostCreateRequest(BaseModel):
    product_id: str
    caption: Optional[str] = Field(default=None, max_length=1000)
    observed_price: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    location_pin: Optional[str] = Field(default=None, max_length=80)


class CommentCreateRequest(BaseModel):
    content: str = Field(min_length=1, max_length=1000)
    parent_id: Optional[str] = None


class CommentOut(BaseModel):
    id: str
    user_id: str
    username: str
    display_name: str
    avatar_url: Optional[str] = None
    parent_id: Optional[str] = None
    content: str
    created_at: datetime
    replies: List["CommentOut"] = []


class PostOut(BaseModel):
    id: str
    user_id: str
    username: str
    display_name: str
    avatar_url: Optional[str] = None
    caption: Optional[str] = None
    observed_price: Optional[Decimal] = None
    currency: str = "INR"
    location_pin: Optional[str] = None
    price_observed_at: Optional[datetime] = None
    price_disclaimer: str = "Community reported — not independently verified."
    likes_count: int = 0
    comments_count: int = 0
    is_liked: bool = False
    product: ProductSummaryOut
    created_at: datetime


class NotificationOut(BaseModel):
    id: str
    type: str
    title: str
    body: Optional[str] = None
    actor_username: Optional[str] = None
    target_type: Optional[str] = None
    target_id: Optional[str] = None
    is_read: bool
    created_at: datetime
