import time
from typing import Dict, Optional

import redis

from app.core.config import get_settings


class CacheStore:
    """Redis wrapper with automatic in-memory fallback for local/test runs."""

    def __init__(self, redis_url: str):
        self._memory_kv: Dict[str, tuple[str, Optional[float]]] = {}
        self._memory_counters: Dict[str, tuple[int, float]] = {}
        self._client: Optional[redis.Redis] = None
        self._redis_url = redis_url

    def _get_client(self) -> Optional[redis.Redis]:
        if self._client is not None:
            return self._client
        try:
            client = redis.from_url(self._redis_url, decode_responses=True, socket_connect_timeout=0.5)
            client.ping()
            self._client = client
            return self._client
        except Exception:
            return None

    def set_with_ttl(self, key: str, value: str, ttl_seconds: int) -> None:
        client = self._get_client()
        if client is not None:
            try:
                client.setex(key, ttl_seconds, value)
                return
            except Exception:
                pass
        self._memory_kv[key] = (value, time.time() + ttl_seconds)

    def exists(self, key: str) -> bool:
        client = self._get_client()
        if client is not None:
            try:
                return bool(client.exists(key))
            except Exception:
                pass
        item = self._memory_kv.get(key)
        if not item:
            return False
        _, expires_at = item
        if expires_at is not None and time.time() > expires_at:
            self._memory_kv.pop(key, None)
            return False
        return True

    def incr_with_window(self, key: str, window_seconds: int) -> int:
        client = self._get_client()
        if client is not None:
            try:
                pipe = client.pipeline()
                pipe.incr(key)
                pipe.expire(key, window_seconds, nx=True)
                result = pipe.execute()
                return int(result[0])
            except Exception:
                pass

        now = time.time()
        current = self._memory_counters.get(key)
        if not current or now > current[1]:
            self._memory_counters[key] = (1, now + window_seconds)
            return 1
        count = current[0] + 1
        self._memory_counters[key] = (count, current[1])
        return count


settings = get_settings()
cache_store = CacheStore(settings.redis_url)
