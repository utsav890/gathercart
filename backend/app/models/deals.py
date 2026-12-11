from datetime import datetime
from decimal import Decimal

from sqlalchemy import DateTime, ForeignKey, Index, Integer, Numeric, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.user import new_uuid, utcnow


class ProductListing(Base):
    __tablename__ = "product_listings"
    __table_args__ = (
        Index("ix_product_listings_product_platform", "product_id", "platform"),
        Index("ix_product_listings_platform_pid", "platform", "platform_product_id"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[str] = mapped_column(String(80), nullable=False)
    platform_id: Mapped[str | None] = mapped_column(String(60), nullable=True, index=True)
    parent_platform: Mapped[str | None] = mapped_column(String(80), nullable=True)
    service_type: Mapped[str | None] = mapped_column(String(40), nullable=True)
    platform_product_id: Mapped[str | None] = mapped_column(String(120), nullable=True)
    original_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    canonical_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    availability: Mapped[str] = mapped_column(String(40), default="unknown", nullable=False)  # in_stock, out_of_stock, unknown
    location: Mapped[str | None] = mapped_column(String(80), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    observations: Mapped[list["PriceObservation"]] = relationship(back_populates="listing", cascade="all, delete-orphan")


class PriceObservation(Base):
    __tablename__ = "price_observations"
    __table_args__ = (
        Index("ix_price_obs_product_status", "product_id", "verification_status"),
        Index("ix_price_obs_listing_observed", "listing_id", "observed_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    listing_id: Mapped[str] = mapped_column(String(36), ForeignKey("product_listings.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    platform: Mapped[str] = mapped_column(String(80), nullable=False)
    price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    mrp: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    discount_percent: Mapped[Decimal | None] = mapped_column(Numeric(5, 2), nullable=True)
    delivery_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), server_default="0.00", nullable=False)
    handling_fee: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=Decimal("0.00"), server_default="0.00", nullable=False)
    effective_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(10), default="INR", nullable=False)
    location: Mapped[str | None] = mapped_column(String(80), nullable=True)
    source: Mapped[str] = mapped_column(String(40), default="community", nullable=False)  # structured_metadata, community, admin_verified
    verification_method: Mapped[str] = mapped_column(String(40), default="manual_submission", nullable=False)
    evidence_url: Mapped[str | None] = mapped_column(String(2048), nullable=True)
    evidence_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    verification_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending, verified, community_confirmed, expired, rejected
    observed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)

    listing: Mapped["ProductListing"] = relationship(back_populates="observations")


class VerifiedDeal(Base):
    __tablename__ = "verified_deals"
    __table_args__ = (
        UniqueConstraint("product_id", name="uq_verified_deals_product"),
        Index("ix_verified_deals_status_savings", "status", "savings_percentage"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    cheapest_listing_id: Mapped[str] = mapped_column(String(36), ForeignKey("product_listings.id", ondelete="CASCADE"), nullable=False)
    cheapest_observation_id: Mapped[str] = mapped_column(String(36), ForeignKey("price_observations.id", ondelete="CASCADE"), nullable=False)
    platform: Mapped[str] = mapped_column(String(80), nullable=False)
    comparison_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    available_stores_count: Mapped[int] = mapped_column(Integer, default=2, nullable=False)
    cheapest_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    competitor_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    effective_price: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    savings_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2), nullable=False)
    savings_percentage: Mapped[Decimal] = mapped_column(Numeric(5, 2), nullable=False)
    status: Mapped[str] = mapped_column(String(20), default="active", nullable=False)  # active, expired
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)


class DealConfirmation(Base):
    __tablename__ = "deal_confirmations"
    __table_args__ = (
        UniqueConstraint("observation_id", "user_id", name="uq_deal_conf_obs_user"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    deal_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("verified_deals.id", ondelete="CASCADE"), nullable=True)
    observation_id: Mapped[str] = mapped_column(String(36), ForeignKey("price_observations.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    evidence_hash: Mapped[str | None] = mapped_column(String(128), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DealReport(Base):
    __tablename__ = "deal_reports"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    deal_id: Mapped[str] = mapped_column(String(36), ForeignKey("verified_deals.id", ondelete="CASCADE"), nullable=False)
    user_id: Mapped[str] = mapped_column(String(36), ForeignKey("users.id", ondelete="CASCADE"), nullable=False)
    reason: Mapped[str] = mapped_column(Text, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SharedProduct(Base):
    __tablename__ = "shared_products"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    product_id: Mapped[str] = mapped_column(String(36), ForeignKey("products.id", ondelete="CASCADE"), nullable=False)
    share_slug: Mapped[str] = mapped_column(String(64), unique=True, index=True, nullable=False)
    shared_by: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class SearchSession(Base):
    __tablename__ = "search_sessions"
    __table_args__ = (
        Index("ix_search_sessions_normalized_created", "normalized_query", "created_at"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    user_id: Mapped[str | None] = mapped_column(String(36), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    raw_query: Mapped[str] = mapped_column(String(1024), nullable=False)
    normalized_query: Mapped[str] = mapped_column(String(512), nullable=False, index=True)
    query_type: Mapped[str] = mapped_column(String(20), default="natural_language", nullable=False)
    location: Mapped[str | None] = mapped_column(String(80), nullable=True)
    identified_product_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[str] = mapped_column(String(32), default="completed", nullable=False)
    current_stage: Mapped[str] = mapped_column(String(64), default="preparing_results", nullable=False)
    stages_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    results_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    web_discovery_json: Mapped[str | None] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

