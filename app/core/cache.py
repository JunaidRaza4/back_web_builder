"""Lightweight TTL cache (Redis when configured, bounded in-memory fallback)."""

import json
import time
from typing import Any

from app.core.config import get_settings


class TTLCache:
    def __init__(self, max_entries: int = 512) -> None:
        self._max_entries = max_entries
        self._store: dict[str, tuple[float, Any]] = {}

    async def get(self, key: str) -> Any | None:
        settings = get_settings()
        if settings.cache_ttl_seconds <= 0:
            return None
        if settings.redis_url:
            try:
                import redis.asyncio as aioredis

                client = aioredis.from_url(settings.redis_url, decode_responses=True)
                async with client:
                    raw = await client.get(f"cache:{key}")
                    return json.loads(raw) if raw is not None else None
            except Exception:
                pass

        entry = self._store.get(key)
        if entry is None:
            return None
        expires_at, value = entry
        if time.monotonic() > expires_at:
            self._store.pop(key, None)
            return None
        return value

    async def set(self, key: str, value: Any, *, ttl_seconds: int | None = None) -> None:
        settings = get_settings()
        ttl = settings.cache_ttl_seconds if ttl_seconds is None else ttl_seconds
        if ttl <= 0:
            return
        if settings.redis_url:
            try:
                import redis.asyncio as aioredis

                client = aioredis.from_url(settings.redis_url, decode_responses=True)
                async with client:
                    await client.setex(f"cache:{key}", ttl, json.dumps(value, default=str))
                    return
            except Exception:
                pass

        if len(self._store) >= self._max_entries:
            oldest = min(self._store.items(), key=lambda item: item[1][0])[0]
            self._store.pop(oldest, None)
        self._store[key] = (time.monotonic() + ttl, value)


shared_cache = TTLCache()
