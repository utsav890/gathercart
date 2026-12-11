from datetime import datetime
from decimal import Decimal
from typing import List, Optional

from pydantic import BaseModel, Field

from app.schemas.product import ProductSummaryOut


class DealSubmitRequest(BaseModel):
    product_id: Optional[str] = None
    url: str = Field(min_length=4, max_length=2048)
    title: Optional[str] = Field(default=None, max_length=200)
    brand: Optional[str] = Field(default=None, max_length=100)
    category_slug: Optional[str] = Field(default=None, max_length=80)
    platform: Optional[str] = Field(default=None, max_length=80)
    pack_size: Optional[str] = Field(default=None, max_length=80)
    variant: Optional[str] = Field(default=None, max_length=100)
    image_url: Optional[str] = Field(default=None, max_length=2048)
    price: Decimal = Field(gt=0, max_digits=12, decimal_places=2)
    mrp: Optional[Decimal] = Field(default=None, gt=0, max_digits=12, decimal_places=2)
    delivery_fee: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=10, decimal_places=2)
    handling_fee: Decimal = Field(default=Decimal("0.00"), ge=0, max_digits=10, decimal_places=2)
    currency: str = Field(default="INR", min_length=3, max_length=10)
    location: Optional[str] = Field(default=None, max_length=80)
    availability: str = Field(default="in_stock", pattern=r"^(in_stock|out_of_stock|unknown)$")
    evidence_url: Optional[str] = Field(default=None, max_length=2048)
    auto_verify_if_admin: bool = True


class DealConfirmRequest(BaseModel):
    evidence_url: Optional[str] = Field(default=None, max_length=2048)


class DealReportRequest(BaseModel):
    reason: str = Field(min_length=3, max_length=500)


class DealModerateRequest(BaseModel):
    status: str = Field(pattern=r"^(verified|rejected|expired)$")


class MatchCheckRequest(BaseModel):
    title_a: str
    brand_a: Optional[str] = None
    pack_size_a: Optional[str] = None
    variant_a: Optional[str] = None
    category_a: Optional[str] = None
    title_b: str
    brand_b: Optional[str] = None
    pack_size_b: Optional[str] = None
    variant_b: Optional[str] = None
    category_b: Optional[str] = None


class VerifiedDealOut(BaseModel):
    id: str
    product_id: str
    platform: str
    comparison_count: int
    available_stores_count: int
    cheapest_price: Decimal
    competitor_price: Decimal
    effective_price: Decimal
    savings_amount: Decimal
    savings_percentage: Decimal
    status: str
    verified_at: datetime
    expires_at: Optional[datetime] = None
    cheapest_url: str
    verification_label: str = "Cheapest among checked stores"
    product: ProductSummaryOut


class PendingObservationOut(BaseModel):
    id: str
    product_id: str
    product_title: str
    product_image_url: Optional[str] = None
    platform: str
    price: Decimal
    effective_price: Decimal
    currency: str
    location: Optional[str] = None
    verification_status: str
    evidence_url: Optional[str] = None
    confirmations_count: int = 0
    observed_at: datetime
    original_url: str
