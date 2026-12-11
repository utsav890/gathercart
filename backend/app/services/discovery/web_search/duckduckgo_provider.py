import time
import httpx
from typing import List, Optional
from urllib.parse import urlparse

from bs4 import BeautifulSoup

from app.core.config import get_settings
from app.services.discovery.web_search.base_provider import (
    BaseWebSearchProvider,
    WebSearchResponse,
    WebSearchResult,
)


class DuckDuckGoProvider(BaseWebSearchProvider):
    provider_name = "duckduckgo"
    SEARCH_URL = "https://html.duckduckgo.com/html/"

    def __init__(self):
        self._settings = get_settings()
        self._timeout = self._settings.web_search_timeout_seconds
        self._headers = {
            "User-Agent": "GatherCartBot/1.0 (+https://gathercart.app)",
            "Accept": "text/html,application/xhtml+xml;q=0.9,*/*;q=0.8",
            "Accept-Language": "en-IN,en;q=0.9",
        }

    def is_configured(self) -> bool:
        return self._settings.ddg_enabled

    def get_rate_limit(self) -> dict:
        return {"requests_per_minute": 10, "requests_per_day": 500}

    async def search(
        self,
        query: str,
        *,
        domains: Optional[List[str]] = None,
        max_results: int = 10,
    ) -> WebSearchResponse:
        params = {
            "q": query,
            "kl": "in-en",  # India English
        }

        start_time = time.time()
        try:
            async with httpx.AsyncClient(timeout=self._timeout, headers=self._headers) as client:
                resp = await client.post(self.SEARCH_URL, data=params)
                latency_ms = int((time.time() - start_time) * 1000)

                if resp.status_code != 200:
                    return WebSearchResponse(
                        query=query,
                        provider=self.provider_name,
                        results=[],
                        status="failed",
                        error_message=f"HTTP {resp.status_code}",
                        latency_ms=latency_ms,
                    )

                html = resp.text
                soup = BeautifulSoup(html, "html.parser")

                results: List[WebSearchResult] = []
                result_elements = soup.select(".result__snippet, .result__title, .links_main a")

                # Parse results from DDG HTML structure
                for idx, elem in enumerate(result_elements):
                    if len(results) >= max_results:
                        break

                    title = None
                    url = None
                    snippet = None

                    # Try different selectors for DDG result structure
                    title_elem = elem.select_one(".result__title a, .result__snippet a, a.result__url")
                    if title_elem:
                        title = title_elem.get_text(strip=True)
                        url = title_elem.get("href")

                    snippet_elem = elem.select_one(".result__snippet, .result__snippet a")
                    if snippet_elem:
                        snippet = snippet_elem.get_text(strip=True)

                    if not url and elem.name == "a":
                        url = elem.get("href")

                    if url and url.startswith("/"):
                        # Handle relative URLs
                        continue

                    if url and url.startswith("http"):
                        domain = urlparse(url).netloc.lower().replace("www.", "")

                        # Filter by domains if provided
                        if domains and not any(d in domain for d in domains):
                            continue

                        results.append(
                            WebSearchResult(
                                title=title,
                                url=url,
                                domain=domain,
                                snippet=snippet,
                                raw_data={"html_snippet": str(elem)[:500]},
                                position=idx,
                            )
                        )

                # Fallback: try to find all links in results
                if len(results) < 3:
                    for link in soup.select(".results a.result__url, .results .result__snippet a"):
                        if len(results) >= max_results:
                            break
                        url = link.get("href")
                        if url and url.startswith("http"):
                            domain = urlparse(url).netloc.lower().replace("www.", "")
                            if domains and not any(d in domain for d in domains):
                                continue
                            title = link.get_text(strip=True)
                            results.append(
                                WebSearchResult(
                                    title=title,
                                    url=url,
                                    domain=domain,
                                    snippet=None,
                                    raw_data={},
                                    position=len(results),
                                )
                            )

                return WebSearchResponse(
                    query=query,
                    provider=self.provider_name,
                    results=results[:max_results],
                    status="completed" if results else "completed",
                    latency_ms=latency_ms,
                    results_count=len(results),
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