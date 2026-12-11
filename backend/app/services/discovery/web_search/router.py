import asyncio
import time
from dataclasses import dataclass
from typing import List, Optional, Dict, Any

from app.core.config import get_settings
from app.services.discovery.web_search.base_provider import (
    BaseWebSearchProvider,
    WebSearchResponse,
    WebSearchResult,
)
from app.services.discovery.web_search.cache import get_web_search_cache
from app.services.discovery.web_search.deduplication import deduplicate_urls, get_all_allowed_domains


@dataclass
class RouterConfig:
    max_total_results: int = 20
    max_results_per_provider: int = 10
    min_results_before_fallback: int = 3
    timeout_seconds: float = 10.0
    max_retries: int = 2


class TokenBucketRateLimiter:
    def __init__(self, rate_per_minute: int, burst: int = 5):
        self.rate = rate_per_minute / 60.0
        self.burst = burst
        self.tokens = float(burst)
        self.last_update = time.time()

    async def acquire(self) -> None:
        while True:
            now = time.time()
            self.tokens = min(self.burst, self.tokens + (now - self.last_update) * self.rate)
            self.last_update = now
            if self.tokens >= 1:
                self.tokens -= 1
                return
            await asyncio.sleep(0.1)


class WebSearchRouter:
    def __init__(
        self,
        providers: List[BaseWebSearchProvider],
        config: Optional[RouterConfig] = None,
    ):
        self._settings = get_settings()
        self._providers = providers
        self._config = config or RouterConfig()
        self._cache = get_web_search_cache()
        self._rate_limiters: Dict[str, TokenBucketRateLimiter] = {}

        for provider in providers:
            limits = provider.get_rate_limit()
            rpm = limits.get("requests_per_minute", 20)
            self._rate_limiters[provider.provider_name] = TokenBucketRateLimiter(rpm)

    async def search(
        self,
        queries: List[str],
        *,
        domains: Optional[List[str]] = None,
    ) -> List[WebSearchResult]:
        """
        Execute multiple queries across providers with fallback.
        Returns deduplicated, sorted results.
        """
        all_results: List[WebSearchResult] = []
        allowed_domains = domains or get_all_allowed_domains()

        for query in queries:
            if len(all_results) >= self._config.max_total_results:
                break

            query_results = await self._execute_query_with_fallback(query, allowed_domains)
            all_results.extend(query_results)

        # Deduplicate across all queries
        return self._deduplicate_results(all_results)[: self._config.max_total_results]

    async def _execute_query_with_fallback(
        self,
        query: str,
        domains: List[str],
    ) -> List[WebSearchResult]:
        """Try providers in order until min_results achieved or all exhausted."""
        provider_order = ["tavily", "brave", "duckduckgo"]

        for provider_name in provider_order:
            provider = next((p for p in self._providers if p.provider_name == provider_name), None)
            if not provider:
                continue
            if not provider.is_configured():
                continue

            # Check cache first
            cached = await self._cache.get(query, provider_name)
            if cached and cached.results:
                results = [WebSearchResult(**r) for r in cached.results]
                if len(results) >= self._config.min_results_before_fallback:
                    return results

            # Rate limit
            limiter = self._rate_limiters.get(provider_name)
            if limiter:
                await limiter.acquire()

            # Execute with retries
            response = await self._execute_with_retries(provider, query, domains)

            if response.results:
                # Cache successful results
                await self._cache.set(
                    query,
                    provider_name,
                    [r.__dict__ for r in response.results],
                    ttl_seconds=self._settings.web_search_cache_ttl_hours * 3600,
                )

            if response.status == "completed" and len(response.results) >= self._config.min_results_before_fallback:
                return response.results

            # If quota exceeded or rate limited, try next provider
            if response.status in ("quota_exceeded", "rate_limited"):
                continue

            # If we got some results but not enough, keep them and try next provider for more
            if response.results:
                # Continue to next provider to get more results
                pass
            else:
                # No results, try next provider
                continue

        # If we reach here, return whatever we got from the last provider
        return []

    async def _execute_with_retries(
        self,
        provider: BaseWebSearchProvider,
        query: str,
        domains: List[str],
    ) -> WebSearchResponse:
        last_response = None
        for attempt in range(self._config.max_retries + 1):
            response = await provider.search(
                query,
                domains=domains,
                max_results=self._config.max_results_per_provider,
            )
            last_response = response

            if response.status == "completed":
                return response

            if response.status in ("rate_limited", "quota_exceeded"):
                # Don't retry these, fall through to next provider
                return response

            if attempt < self._config.max_retries:
                await asyncio.sleep(0.5 * (attempt + 1))  # Exponential backoff

        return last_response or WebSearchResponse(
            query=query,
            provider=provider.provider_name,
            results=[],
            status="failed",
            error_message="Max retries exceeded",
        )

    def _deduplicate_results(self, results: List[WebSearchResult]) -> List[WebSearchResult]:
        """Deduplicate by normalized URL, preserve best position."""
        seen: Dict[str, WebSearchResult] = {}
        for result in results:
            norm_url = result.url.lower()
            if norm_url not in seen or result.position < seen[norm_url].position:
                seen[norm_url] = result

        # Sort by position
        return sorted(seen.values(), key=lambda r: r.position)


def get_web_search_router() -> WebSearchRouter:
    """Factory function to create router with all providers."""
    from app.services.discovery.web_search.tavily_provider import TavilyProvider
    from app.services.discovery.web_search.brave_provider import BraveProvider
    from app.services.discovery.web_search.duckduckgo_provider import DuckDuckGoProvider

    providers = [
        TavilyProvider(),
        BraveProvider(),
        DuckDuckGoProvider(),
    ]
    return WebSearchRouter(providers)