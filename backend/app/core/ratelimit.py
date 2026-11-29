import time
from threading import Lock

import redis

from app.core.config import get_settings


class _MemoryCounter:
    def __init__(self) -> None:
        self._data: dict[str, tuple[int, float]] = {}
        self._lock = Lock()

    def hit(self, key: str, window_seconds: int) -> int:
        now = time.monotonic()
        with self._lock:
            count, expires = self._data.get(key, (0, now + window_seconds))
            if now >= expires:
                count, expires = 0, now + window_seconds
            count += 1
            self._data[key] = (count, expires)
            return count

    def clear(self) -> None:
        with self._lock:
            self._data.clear()


memory_counter = _MemoryCounter()
_redis: redis.Redis | None = None


def _redis_client() -> redis.Redis:
    global _redis
    if _redis is None:
        _redis = redis.Redis.from_url(get_settings().redis_url)
    return _redis


def hit(key: str, window_seconds: int) -> int:
    """Count one event in a fixed window and return how many happened in it so far."""
    if get_settings().ratelimit_backend == "memory":
        return memory_counter.hit(key, window_seconds)
    client = _redis_client()
    full_key = f"rl:{key}"
    pipe = client.pipeline()
    pipe.incr(full_key)
    pipe.expire(full_key, window_seconds, nx=True)
    count, _ = pipe.execute()
    return int(count)


def allow(key: str, limit: int, window_seconds: int) -> bool:
    return hit(key, window_seconds) <= limit
