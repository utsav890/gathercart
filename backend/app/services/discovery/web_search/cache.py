import json
from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional

import redis.asyncio as redis

from app.core.config import get_settings


@dataclass
class CachedSearchResult:
    query: str
    provider: str
    results: List[Dict[str, Any]]
    cached_at: str
    expires_at: str


class WebSearchCache(ABC):
    @abstractmethod
    async def get(self, query: str, provider: str) -> Optional[CachedSearchResult]:
        pass

    @abstractmethod
    async def set(
        self,
        query: str,
        provider: str,
        results: List[Dict[str, Any]],
        ttl_seconds: int = 86400,
    ) -> None:
        pass

    @abstractmethod
    async def invalidate(self, query: str, provider: str) -> None:
        pass


class RedisWebSearchCache(WebSearchCache):
    def __init__(self):
        self._settings = get_settings()
        self._client: Optional[redis.Redis] = None

    async def _get_client(self) -> Optional[redis.Redis]:
        if self._client is None:
            try:
                self._client = redis.from_url(
                    self._settings.redis_url,
                    encoding="utf-8",
                    decode_responses=True,
                )
                await self._client.ping()
            except Exception:
                self._client = None
        return self._client

    def _cache_key(self, query: str, provider: str) -> str:
        import hashlib
        key = f"{provider}:{query}"
        return f"websearch:{hashlib.sha256(key.encode()).hexdigest()[:32]}"

    async def get(self, query: str, provider: str) -> Optional[CachedSearchResult]:
        client = await self._get_client()
        if not client:
            return None
        try:
            data = await client.get(self._cache_key(query, provider))
            if data:
                parsed = json.loads(data)
                return CachedSearchResult(**parsed)
        except Exception:
            pass
        return None

    async def set(
        self,
        query: str,
        provider: str,
        results: List[Dict[str, Any]],
        ttl_seconds: int = 86400,
    ) -> None:
        client = await self._get_client()
        if not client:
            return
        try:
            cached = CachedSearchResult(
                query=query,
                provider=provider,
                results=results,
                cached_at=datetime.now(timezone.utc).isoformat(),
                expires_at=datetime.now(timezone.utc).isoformat(),
            )
            await client.setex(
                self._cache_key(query, provider),
                ttl_seconds,
                json.dumps(cached.__dict__, default=str),
            )
        except Exception:
            pass

    async def invalidate(self, query: str, provider: str) -> None:
        client = await self._get_client()
        if not client:
            return
        try:
            await client.delete(self._cache_key(query, provider))
        except Exception:
            pass


class DBWebSearchCache(WebSearchCache):
    """Database-backed fallback when Redis unavailable."""

    def __init__(self, db_session_factory):
        self._db_session_factory = db_session_factory

    async def get(self, query: str, provider: str) -> Optional[CachedSearchResult]:
        # For simplicity, skip DB cache in this implementation
        # Could be implemented using WebSearchQuery/WebSearchResult tables
        return None

    async def set(
        self,
        query: str,
        provider: str,
        results: List[Dict[str, Any]],
        ttl_seconds: int = 86400,
    ) -> None:
        pass

    async def invalidate(self, query: str, provider: str) -> None:
        pass


_web_search_cache: Optional[WebSearchCache] = None


def get_web_search_cache() -> WebSearchCache:
    global _web_search_cache
    if _web_search_cache is None:
        _web_search_cache = RedisWebSearchCache()
    return _web_search_cache