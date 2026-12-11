from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional


@dataclass
class WebSearchResult:
    title: Optional[str]
    url: str
    domain: str
    snippet: Optional[str]
    raw_data: Dict[str, Any]
    position: int
    retrieval_timestamp: str = field(default_factory=lambda: datetime.now(timezone.utc).isoformat())


@dataclass
class WebSearchResponse:
    query: str
    provider: str
    results: List[WebSearchResult]
    status: str  # completed, rate_limited, quota_exceeded, failed
    error_message: Optional[str] = None
    latency_ms: int = 0
    results_count: int = 0


class BaseWebSearchProvider(ABC):
    provider_name: str = "base"

    @abstractmethod
    async def search(
        self,
        query: str,
        *,
        domains: Optional[List[str]] = None,
        max_results: int = 10,
    ) -> WebSearchResponse:
        """Execute search and return structured results."""
        pass

    @abstractmethod
    def is_configured(self) -> bool:
        """Check if provider has required API keys."""
        pass

    @abstractmethod
    def get_rate_limit(self) -> Dict[str, int]:
        """Return rate limit config: {requests_per_minute, requests_per_day}."""
        pass