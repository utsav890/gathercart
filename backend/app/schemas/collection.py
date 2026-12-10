from datetime import datetime
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.product import ProductSummaryOut


class CollectionCreateRequest(BaseModel):
    title: str = Field(min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)
    cover_image_url: Optional[str] = Field(default=None, max_length=2048)
    is_public: bool = True


class CollectionUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=120)
    description: Optional[str] = Field(default=None, max_length=1000)
    cover_image_url: Optional[str] = Field(default=None, max_length=2048)
    is_public: Optional[bool] = None


class CollectionAddItemRequest(BaseModel):
    product_id: str
    note: Optional[str] = Field(default=None, max_length=300)


class CollectionItemOut(BaseModel):
    id: str
    note: Optional[str] = None
    added_by_username: str
    product: ProductSummaryOut
    created_at: datetime


class CollectionOut(BaseModel):
    id: str
    owner_id: str
    owner_username: str
    owner_display_name: str
    title: str
    description: Optional[str] = None
    cover_image_url: Optional[str] = None
    is_public: bool
    share_slug: str
    items_count: int = 0
    saves_count: int = 0
    is_saved: bool = False
    created_at: datetime
    updated_at: datetime


class CollectionDetailOut(CollectionOut):
    items: List[CollectionItemOut] = []
