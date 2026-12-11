from datetime import datetime
from typing import List, Optional

from sqlalchemy import DateTime, ForeignKey, Index, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base
from app.models.user import new_uuid, utcnow


class WebSearchQuery(Base):
    __tablename__ = "web_search_queries"
    __table_args__ = (
        Index("ix_web_search_queries_session_created", "search_session_id", "created_at"),
        Index("ix_web_search_queries_provider_status", "provider", "status"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    search_session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("search_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    query_text: Mapped[str] = mapped_column(String(512), nullable=False)
    provider: Mapped[str] = mapped_column(String(40), nullable=False)  # tavily, duckduckgo, brave
    provider_request_id: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)
    status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending, completed, failed, rate_limited, quota_exceeded
    results_count: Mapped[int] = mapped_column(Integer, default=0)
    error_message: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    latency_ms: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class WebSearchResult(Base):
    __tablename__ = "web_search_results"
    __table_args__ = (
        Index("ix_web_search_results_query_position", "query_id", "position"),
        Index("ix_web_search_results_domain", "domain"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    query_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("web_search_queries.id", ondelete="CASCADE"), nullable=False, index=True
    )
    title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    url: Mapped[str] = mapped_column(String(2048), nullable=False)
    domain: Mapped[str] = mapped_column(String(255), nullable=False)
    snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    raw_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)  # Full provider response
    position: Mapped[int] = mapped_column(Integer, default=0)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)


class DiscoveredProductUrl(Base):
    __tablename__ = "discovered_product_urls"
    __table_args__ = (
        Index("ix_discovered_urls_session_platform", "search_session_id", "platform_id"),
        Index("ix_discovered_urls_extraction_status", "extraction_status"),
        Index("ix_discovered_urls_canonical", "canonical_url"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=new_uuid)
    search_session_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("search_sessions.id", ondelete="CASCADE"), nullable=False, index=True
    )
    canonical_url: Mapped[str] = mapped_column(String(2048), nullable=False)
    original_urls: Mapped[str] = mapped_column(Text, nullable=False)  # JSON array of source URLs
    platform_id: Mapped[Optional[str]] = mapped_column(String(60), nullable=True)
    platform_name: Mapped[Optional[str]] = mapped_column(String(80), nullable=True)
    title: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    snippet: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    source_providers: Mapped[str] = mapped_column(String(200), nullable=False)  # JSON array
    source_query_ids: Mapped[str] = mapped_column(String(500), nullable=False)  # JSON array
    extraction_status: Mapped[str] = mapped_column(
        String(30), default="pending", nullable=False
    )  # pending, extracting, extracted, failed, restricted, not_product_page
    extraction_error: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    extracted_metadata_json: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=utcnow, nullable=False)
    extracted_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)