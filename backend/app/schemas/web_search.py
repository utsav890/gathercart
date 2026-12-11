from datetime import datetime
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field


class WebSearchResultSchema(BaseModel):
    title: Optional[str] = None
    url: str
    domain: str
    snippet: Optional[str] = None
    raw_data: Dict[str, Any] = Field(default_factory=dict)
    position: int = 0
    retrieval_timestamp: str


class WebSearchResponseSchema(BaseModel):
    query: str
    provider: str
    results: List[WebSearchResultSchema]
    status: str  # completed, rate_limited, quota_exceeded, failed
    error_message: Optional[str] = None
    latency_ms: int = 0
    results_count: int = 0


class WebSearchQueryCreate(BaseModel):
    search_session_id: str
    query_text: str = Field(min_length=1, max_length=512)
    provider: str
    provider_request_id: Optional[str] = None


class WebSearchQueryUpdate(BaseModel):
    status: Optional[str] = None
    results_count: Optional[int] = None
    error_message: Optional[str] = None
    latency_ms: Optional[int] = None
    completed_at: Optional[datetime] = None


class WebSearchQueryResponse(BaseModel):
    id: str
    search_session_id: str
    query_text: str
    provider: str
    provider_request_id: Optional[str] = None
    status: str
    results_count: int
    error_message: Optional[str] = None
    latency_ms: Optional[int] = None
    created_at: datetime
    completed_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class WebSearchResultCreate(BaseModel):
    query_id: str
    title: Optional[str] = None
    url: str
    domain: str
    snippet: Optional[str] = None
    raw_json: Optional[str] = None
    position: int = 0


class WebSearchResultResponse(BaseModel):
    id: str
    query_id: str
    title: Optional[str] = None
    url: str
    domain: str
    snippet: Optional[str] = None
    raw_json: Optional[str] = None
    position: int
    created_at: datetime

    class Config:
        from_attributes = True


class DiscoveredProductUrlCreate(BaseModel):
    search_session_id: str
    canonical_url: str
    original_urls: List[str]
    platform_id: Optional[str] = None
    platform_name: Optional[str] = None
    title: Optional[str] = None
    snippet: Optional[str] = None
    source_providers: List[str]
    source_query_ids: List[str]


class DiscoveredProductUrlUpdate(BaseModel):
    extraction_status: Optional[str] = None
    extraction_error: Optional[str] = None
    extracted_metadata_json: Optional[str] = None
    extracted_at: Optional[datetime] = None


class DiscoveredProductUrlResponse(BaseModel):
    id: str
    search_session_id: str
    canonical_url: str
    original_urls: List[str]
    platform_id: Optional[str] = None
    platform_name: Optional[str] = None
    title: Optional[str] = None
    snippet: Optional[str] = None
    source_providers: List[str]
    source_query_ids: List[str]
    extraction_status: str
    extraction_error: Optional[str] = None
    extracted_metadata_json: Optional[str] = None
    created_at: datetime
    extracted_at: Optional[datetime] = None

    class Config:
        from_attributes = True


class WebDiscoverySummary(BaseModel):
    discovered_count: int
    extraction_summary: Dict[str, int]
    provider_usage_stats: Dict[str, Dict[str, int]]
    plan_method: str
    queries_executed: int