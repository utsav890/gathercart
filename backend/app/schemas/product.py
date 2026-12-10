from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field


class CategoryOut(BaseModel):
    id: str
    name: str
    slug: str
    icon: Optional[str] = None


class ProductLinkOut(BaseModel):
    id: str
    url: str
    domain: str
    platform: str
    is_primary: bool
    is_suspicious: bool
    warning_reason: Optional[str] = None


class PriceReportCreate(BaseModel):
    observed_price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    store_name: Optional[str] = Field(default=None, max_length=100)
    location_pin: Optional[str] = Field(default=None, max_length=80)
    hide_location: bool = False
    evidence_image_url: Optional[str] = Field(default=None, max_length=2048)
    observed_at: Optional[datetime] = None


class PriceReportOut(BaseModel):
    id: str
    user_id: str
    username: str
    observed_price: Decimal
    currency: str
    store_name: Optional[str] = None
    location_pin: Optional[str] = None
    observed_at: datetime
    evidence_image_url: Optional[str] = None
    disclaimer: str = "Community reported — not independently verified."
    created_at: datetime


class ProductSubmitRequest(BaseModel):
    url: str = Field(min_length=4, max_length=2048)
    title: Optional[str] = Field(default=None, max_length=200)
    brand: Optional[str] = Field(default=None, max_length=100)
    category_slug: Optional[str] = Field(default=None, max_length=80)
    platform: Optional[str] = Field(default=None, max_length=80)
    image_url: Optional[str] = Field(default=None, max_length=2048)
    description: Optional[str] = Field(default=None, max_length=2000)
    tags: Optional[str] = Field(default=None, max_length=300)
    observed_price: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    location_pin: Optional[str] = Field(default=None, max_length=80)
    share_to_feed: bool = True
    caption: Optional[str] = Field(default=None, max_length=1000)
    sku: Optional[str] = Field(default=None, max_length=80)
    gtin: Optional[str] = Field(default=None, max_length=40)
    variant: Optional[str] = Field(default=None, max_length=100)
    pack_size: Optional[str] = Field(default=None, max_length=80)
    extracted_price: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    extracted_currency: Optional[str] = Field(default=None, max_length=10)
    price_type: Optional[str] = Field(default=None, max_length=40)
    extraction_source: Optional[str] = Field(default=None, max_length=40)
    extraction_status: Optional[str] = Field(default=None, max_length=40)
    extraction_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)
    classification_method: Optional[str] = Field(default=None, max_length=40)
    classification_confidence: Optional[float] = Field(default=None, ge=0.0, le=1.0)


class ProductUpdateRequest(BaseModel):
    title: Optional[str] = Field(default=None, min_length=2, max_length=200)
    brand: Optional[str] = Field(default=None, max_length=100)
    description: Optional[str] = Field(default=None, max_length=2000)
    image_url: Optional[str] = Field(default=None, max_length=2048)
    category_slug: Optional[str] = Field(default=None, max_length=80)
    tags: Optional[str] = Field(default=None, max_length=300)
    sku: Optional[str] = Field(default=None, max_length=80)
    gtin: Optional[str] = Field(default=None, max_length=40)
    variant: Optional[str] = Field(default=None, max_length=100)
    pack_size: Optional[str] = Field(default=None, max_length=80)


class LinkPreviewRequest(BaseModel):
    url: str = Field(min_length=4, max_length=2048)


class CheckDuplicateRequest(BaseModel):
    url: Optional[str] = Field(default=None, max_length=2048)
    gtin: Optional[str] = Field(default=None, max_length=40)
    brand: Optional[str] = Field(default=None, max_length=100)
    title: Optional[str] = Field(default=None, max_length=200)
    variant: Optional[str] = Field(default=None, max_length=100)


class ProductSummaryOut(BaseModel):
    id: str
    title: str
    brand: Optional[str] = None
    description: Optional[str] = None
    image_url: Optional[str] = None
    tags: List[str] = []
    category: Optional[CategoryOut] = None
    primary_link: Optional[ProductLinkOut] = None
    latest_observed_price: Optional[Decimal] = None
    latest_currency: Optional[str] = None
    latest_location_pin: Optional[str] = None
    price_disclaimer: str = "Community reported — not independently verified."
    contributor_id: str
    contributor_username: str
    contributor_display_name: str
    contributor_avatar_url: Optional[str] = None
    primary_post_id: Optional[str] = None
    likes_count: int = 0
    comments_count: int = 0
    is_liked: bool = False
    saves_count: int = 0
    is_saved: bool = False
    created_at: datetime


class ProductDetailOut(ProductSummaryOut):
    sku: Optional[str] = None
    gtin: Optional[str] = None
    variant: Optional[str] = None
    pack_size: Optional[str] = None
    extracted_price: Optional[Decimal] = None
    extracted_currency: Optional[str] = None
    price_type: Optional[str] = None
    extraction_source: Optional[str] = None
    extraction_status: Optional[str] = None
    extraction_confidence: Optional[float] = None
    classification_method: Optional[str] = None
    classification_confidence: Optional[float] = None
    metadata_checked_at: Optional[datetime] = None
    price_observed_at: Optional[datetime] = None
    last_refresh_status: Optional[str] = None
    last_refresh_reason: Optional[str] = None
    metadata_version: int = 1
    links: List[ProductLinkOut] = []
    price_reports: List[PriceReportOut] = []


class DuplicateCheckResponse(BaseModel):
    exists: bool
    normalized_url: str
    domain: str
    inferred_platform: Optional[str] = None
    is_suspicious: bool = False
    warning_reason: Optional[str] = None
    existing_product: Optional[ProductSummaryOut] = None
