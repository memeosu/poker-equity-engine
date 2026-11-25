"""Response cache: in-process LRU with TTL, optional Redis, behind one tiny interface.

Only deterministic requests are cached (exact equity, seeded Monte Carlo, solvers). A seedless
Monte Carlo request is a fresh random sample each time and is never stored.
"""

from __future__ import annotations

import hashlib
import json
import logging
import threading
import time
from collections import OrderedDict
from collections.abc import Callable
from typing import Any, Protocol

from starlette.concurrency import run_in_threadpool

from .settings import Settings

log = logging.getLogger("pokerapi.cache")


def make_key(namespace: str, payload: Any) -> str:
    """Stable key from a JSON-able canonical payload."""
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":"), default=str)
    return f"pokerapi:v1:{namespace}:{hashlib.sha256(blob.encode()).hexdigest()}"


class Cache(Protocol):
    async def get(self, key: str) -> dict | None: ...

    async def set(self, key: str, value: dict) -> None: ...

    async def clear(self) -> None: ...


class MemoryCache:
    """Thread-safe LRU cache with per-entry TTL."""

    def __init__(
        self,
        max_entries: int = 2048,
        ttl_s: float = 3600.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_entries = max_entries
        self.ttl_s = ttl_s
        self._clock = clock
        self._data: OrderedDict[str, tuple[float, dict]] = OrderedDict()
        self._lock = threading.Lock()

    def __len__(self) -> int:
        return len(self._data)

    async def get(self, key: str) -> dict | None:
        now = self._clock()
        with self._lock:
            item = self._data.get(key)
            if item is None:
                return None
            expires, value = item
            if expires <= now:
                del self._data[key]
                return None
            self._data.move_to_end(key)
            return value

    async def set(self, key: str, value: dict) -> None:
        with self._lock:
            self._data[key] = (self._clock() + self.ttl_s, value)
            self._data.move_to_end(key)
            while len(self._data) > self.max_entries:
                self._data.popitem(last=False)

    async def clear(self) -> None:
        with self._lock:
            self._data.clear()


class RedisCache:
    """Redis backend (JSON values, native TTL). Errors degrade to cache misses."""

    def __init__(self, url: str, ttl_s: float = 3600.0) -> None:
        import redis  # optional dependency: pip install 'pokerapi[redis]'

        self._client = redis.Redis.from_url(url, socket_timeout=1.0, socket_connect_timeout=1.0)
        self.ttl_s = ttl_s

    async def get(self, key: str) -> dict | None:
        def _get() -> dict | None:
            try:
                raw = self._client.get(key)
            except Exception:  # noqa: BLE001 - cache failures must not fail requests
                log.warning("redis get failed", exc_info=True)
                return None
            return json.loads(raw) if raw else None

        return await run_in_threadpool(_get)

    async def set(self, key: str, value: dict) -> None:
        def _set() -> None:
            try:
                self._client.set(key, json.dumps(value), ex=max(1, int(self.ttl_s)))
            except Exception:  # noqa: BLE001
                log.warning("redis set failed", exc_info=True)

        await run_in_threadpool(_set)

    async def clear(self) -> None:
        def _clear() -> None:
            for k in self._client.scan_iter("pokerapi:v1:*"):
                self._client.delete(k)

        await run_in_threadpool(_clear)


def make_cache(settings: Settings) -> Cache:
    if settings.redis_url:
        return RedisCache(settings.redis_url, settings.cache_ttl_s)
    return MemoryCache(settings.cache_max_entries, settings.cache_ttl_s)
