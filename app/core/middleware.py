"""HTTP middleware for correlation/request IDs, timing, and rate limiting."""

import time
import uuid
from collections import defaultdict, deque
from typing import Callable

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from app.core.config import get_settings
from app.core.exceptions import RateLimitError
from app.core.logging import get_logger

logger = get_logger(__name__)


class RequestContextMiddleware(BaseHTTPMiddleware):
    """Assigns correlation/request IDs and emits structured access logs."""

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        request_id = request.headers.get("X-Correlation-ID") or f"req_{uuid.uuid4().hex[:16]}"
        request.state.request_id = request_id
        start = time.perf_counter()

        response = await call_next(request)
        latency_ms = round((time.perf_counter() - start) * 1000, 2)
        response.headers["X-Correlation-ID"] = request_id

        logger.info(
            "http_request",
            extra={
                "extra_fields": {
                    "request_id": request_id,
                    "method": request.method,
                    "path": request.url.path,
                    "status_code": response.status_code,
                    "latency_ms": latency_ms,
                }
            },
        )
        return response


class InMemorySlidingWindowLimiter:
    """Fallback per-process sliding window rate limiter when Redis is not configured."""

    def __init__(self) -> None:
        self._buckets: dict[str, deque[float]] = defaultdict(deque)

    def check(self, key: str, limit: int, window_seconds: int = 60) -> None:
        now = time.monotonic()
        bucket = self._buckets[key]
        cutoff = now - window_seconds
        while bucket and bucket[0] < cutoff:
            bucket.popleft()
        if len(bucket) >= limit:
            raise RateLimitError()
        bucket.append(now)


_fallback_limiter = InMemorySlidingWindowLimiter()


async def enforce_rate_limit(key: str) -> None:
    """Apply rate limiting using Redis when configured, else process-local sliding window."""
    settings = get_settings()
    limit = settings.rate_limit_requests_per_minute
    if settings.redis_url:
        try:
            import redis.asyncio as aioredis

            client = aioredis.from_url(settings.redis_url, decode_responses=True)
            async with client:
                pipe = client.pipeline()
                redis_key = f"ratelimit:{key}"
                pipe.incr(redis_key)
                pipe.expire(redis_key, 60)
                count, _ = await pipe.execute()
                if int(count) > limit:
                    raise RateLimitError()
                return
        except RateLimitError:
            raise
        except Exception:
            # Fail open to local limiter if Redis is temporarily unreachable
            pass
    _fallback_limiter.check(key, limit=limit, window_seconds=60)
