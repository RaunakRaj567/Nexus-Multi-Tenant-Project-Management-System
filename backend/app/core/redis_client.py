import json
import time
from typing import Any, Optional

from redis.asyncio import Redis

from app.core.config import settings


class InMemoryFallbackStore:
    """In-memory cache & rate-limit store used when Redis is not available locally."""

    def __init__(self) -> None:
        self._kv: dict[str, tuple[str, Optional[float]]] = {}
        self._rate: dict[str, list[float]] = {}

    async def get(self, key: str) -> Optional[str]:
        item = self._kv.get(key)
        if not item:
            return None
        val, expires_at = item
        if expires_at is not None and time.time() > expires_at:
            self._kv.pop(key, None)
            return None
        return val

    async def set(self, key: str, value: str, ex: Optional[int] = None) -> None:
        expires_at = time.time() + ex if ex else None
        self._kv[key] = (value, expires_at)

    async def delete(self, *keys: str) -> None:
        for k in keys:
            self._kv.pop(k, None)

    async def delete_pattern(self, pattern: str) -> None:
        prefix = pattern.rstrip("*")
        for k in list(self._kv.keys()):
            if k.startswith(prefix):
                self._kv.pop(k, None)

    async def check_rate_limit(self, key: str, max_requests: int, window_seconds: int) -> bool:
        now = time.time()
        window_start = now - window_seconds
        timestamps = [t for t in self._rate.get(key, []) if t > window_start]
        if len(timestamps) >= max_requests:
            self._rate[key] = timestamps
            return False
        timestamps.append(now)
        self._rate[key] = timestamps
        return True


class CacheClient:
    """Unified Redis / in-memory cache and rate limiter."""

    def __init__(self) -> None:
        self._redis: Optional[Redis] = None
        self._redis_available: Optional[bool] = None
        self._fallback = InMemoryFallbackStore()

    async def _get_redis(self) -> Optional[Redis]:
        if self._redis_available is False:
            return None
        if self._redis is None:
            try:
                client = Redis.from_url(settings.REDIS_URL, decode_responses=True, socket_connect_timeout=0.5)
                await client.ping()
                self._redis = client
                self._redis_available = True
            except Exception:
                self._redis_available = False
                return None
        return self._redis

    async def ping(self) -> bool:
        r = await self._get_redis()
        if not r:
            return False
        try:
            return bool(await r.ping())
        except Exception:
            return False

    async def get_json(self, key: str) -> Optional[Any]:
        r = await self._get_redis()
        raw: Optional[str] = None
        if r:
            try:
                raw = await r.get(key)
            except Exception:
                raw = None
        if raw is None:
            raw = await self._fallback.get(key)
        if raw is None:
            return None
        return json.loads(raw)

    async def set_json(self, key: str, value: Any, ttl_seconds: int = 60) -> None:
        raw = json.dumps(value, default=str)
        r = await self._get_redis()
        if r:
            try:
                await r.set(key, raw, ex=ttl_seconds)
                return
            except Exception:
                pass
        await self._fallback.set(key, raw, ex=ttl_seconds)

    async def invalidate_prefix(self, prefix: str) -> None:
        r = await self._get_redis()
        if r:
            try:
                keys = [k async for k in r.scan_iter(match=f"{prefix}*")]
                if keys:
                    await r.delete(*keys)
            except Exception:
                pass
        await self._fallback.delete_pattern(prefix)

    async def check_rate_limit(self, key: str, max_requests: int, window_seconds: int) -> bool:
        r = await self._get_redis()
        if r:
            try:
                current = await r.incr(key)
                if current == 1:
                    await r.expire(key, window_seconds)
                return current <= max_requests
            except Exception:
                pass
        return await self._fallback.check_rate_limit(key, max_requests, window_seconds)


cache_client = CacheClient()
