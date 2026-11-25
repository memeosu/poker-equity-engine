import asyncio

from pokerapi.cache import MemoryCache, make_key
from pokerapi.ratelimit import TokenBucketLimiter


def run(coro):
    return asyncio.run(coro)


def test_lru_eviction():
    c = MemoryCache(max_entries=2, ttl_s=100)
    run(c.set("a", {"v": 1}))
    run(c.set("b", {"v": 2}))
    assert run(c.get("a")) == {"v": 1}  # refresh a
    run(c.set("c", {"v": 3}))  # evicts b
    assert run(c.get("b")) is None
    assert run(c.get("a")) is not None and run(c.get("c")) is not None


def test_ttl_expiry():
    now = [0.0]
    c = MemoryCache(max_entries=10, ttl_s=5, clock=lambda: now[0])
    run(c.set("a", {"v": 1}))
    now[0] = 4.9
    assert run(c.get("a")) == {"v": 1}
    now[0] = 5.1
    assert run(c.get("a")) is None


def test_make_key_stable():
    assert make_key("x", {"a": 1, "b": 2}) == make_key("x", {"b": 2, "a": 1})
    assert make_key("x", {"a": 1}) != make_key("y", {"a": 1})


def test_token_bucket_refill():
    now = [0.0]
    lim = TokenBucketLimiter(per_minute=60, burst=2, clock=lambda: now[0])
    assert lim.allow("ip")[0] and lim.allow("ip")[0]
    ok, wait = lim.allow("ip")
    assert not ok and 0 < wait <= 1.0
    now[0] = 1.0
    assert lim.allow("ip")[0]
    assert lim.allow("other")[0]
