import time
import httpx
from typing import List, Optional

from app.core.config import get_settings
from app.services.discovery.web_search.base_provider import (
    BaseWebSearchProvider,
    WebSearchResponse,
    WebSearchResult,
)


class TavilyProvider(BaseWebSearchProvider):
    provider_name = "tavily"
    BASE_URL = "https://api.tavily.com"

    def __init__(self):
        self._settings = get_settings()
        self._api_key = self._settings.tavily_api_key
        self._timeout = self._settings.web_search_timeout_seconds

    def is_configured(self) -> bool:
        return bool(self._api_key and self._api_key.strip())

    def get_rate_limit(self) -> dict:
        return {"requests_per_minute": 20, "requests_per_day": 1000}

    async def search(
        self,
        query: str,
        *,
        domains: Optional[List[str]] = None,
        max_results: int = 10,
    ) -> WebSearchResponse:
        if not self.is_configured():
            return WebSearchResponse(
                query=query,
                provider=self.provider_name,
                results=[],
                status="failed",
                error_message="Tavily API key not configured",
            )

        payload = {
            "api_key": self._api_key,
            "query": query,
            "max_results": min(max_results, self._settings.web_search_max_results_per_query),
            "search_depth": "basic",
            "include_answer": False,
            "include_raw_content": False,
        }
        if domains:
            payload["include_domains"] = domains

        start_time = time.time()
        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(f"{self.BASE_URL}/search", json=payload)
                latency_ms = int((time.time() - start_time) * 1000)

                if resp.status_code == 200:
                    data = resp.json()
                    results = []
                    for idx, item in enumerate(data.get("results", [])):
                        url = item.get("url", "")
                        domain = ""
                        try:
                            from urllib.parse import urlparse
                            domain = urlparse(url).netloc.lower().replace("www.", "")
                        except Exception:
                            pass

                        results.append(
                            WebSearchResult(
                                title=item.get("title"),
                                url=url,
                                domain=domain,
                                snippet=item.get("content"),
                                raw_data=item,
                                position=idx,
                            )
                        )

                    return WebSearchResponse(
                        query=query,
                        provider=self.provider_name,
                        results=results,
                        status="completed",
                        latency_ms=latency_ms,
                        results_count=len(results),
                    )

                elif resp.status_code == 429:
                    return WebSearchResponse(
                        query=query,
                        provider=self.provider_name,
                        results=[],
                        status="rate_limited",
                        error_message="Rate limited",
                        latency_ms=latency_ms,
                    )

                elif resp.status_code in (401, 403):
                    return WebSearchResponse(
                        query=query,
                        provider=self.provider_name,
                        results=[],
                        status="failed",
                        error_message=f"Authentication failed: {resp.status_code}",
                        latency_ms=latency_ms,
                    )

                else:
                    return WebSearchResponse(
                        query=query,
                        provider=self.provider_name,
                        results=[],
                        status="failed",
                        error_message=f"HTTP {resp.status_code}: {resp.text[:200]}",
                        latency_ms=latency_ms,
                    )

        except httpx.TimeoutException:
            latency_ms = int((time.time() - start_time) * 1000)
            return WebSearchResponse(
                query=query,
                provider=self.provider_name,
                results=[],
                status="failed",
                error_message="Timeout",
                latency_ms=latency_ms,
            )
        except Exception as exc:
            latency_ms = int((time.time() - start_time) * 1000)
            return WebSearchResponse(
                query=query,
                provider=self.provider_name,
                results=[],
                status="failed",
                error_message=str(exc)[:200],
                latency_ms=latency_ms,
            )