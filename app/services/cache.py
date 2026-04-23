"""Async Redis cache utilities with graceful degradation."""

from __future__ import annotations

import asyncio
import logging
from typing import Final

from redis.asyncio import Redis

from app.config import load_settings


logger = logging.getLogger(__name__)
settings = load_settings()

_CACHE_NAMESPACE: Final[str] = "qrbot"
_redis_client: Redis | None = None
_redis_init_lock = asyncio.Lock()


def _key(name: str) -> str:
    return f"{_CACHE_NAMESPACE}:{name}"


async def init_cache() -> None:
    """Initialize Redis client once for the process."""

    global _redis_client

    if _redis_client is not None:
        return

    if settings.redis_url is None:
        logger.warning("Redis is disabled because REDIS_URL is empty")
        return

    async with _redis_init_lock:
        if _redis_client is not None:
            return

        client = Redis.from_url(
            settings.redis_url,
            encoding="utf-8",
            decode_responses=False,
            socket_connect_timeout=2,
            socket_timeout=2,
            retry_on_timeout=True,
            health_check_interval=30,
        )
        try:
            await client.ping()
        except Exception as error:
            logger.warning(
                "Redis is unavailable (%s), cache layer will be bypassed",
                error.__class__.__name__,
            )
            await client.aclose()
            return

        _redis_client = client
        logger.info("Redis cache initialized")


async def close_cache() -> None:
    """Close Redis connection pool gracefully."""

    global _redis_client

    if _redis_client is None:
        return

    client = _redis_client
    _redis_client = None
    await client.aclose()
    logger.info("Redis cache closed")


async def get_bytes(key_name: str) -> bytes | None:
    """Return binary value from Redis, or None on cache miss/failure."""

    if _redis_client is None:
        return None

    try:
        value = await _redis_client.get(_key(key_name))
    except Exception:
        logger.exception("Redis GET failed for key=%s", key_name)
        return None

    if value is None:
        return None

    if isinstance(value, memoryview):
        return value.tobytes()
    if isinstance(value, bytes):
        return value
    return str(value).encode("utf-8", errors="ignore")


async def set_bytes(key_name: str, value: bytes, ttl_seconds: int) -> bool:
    """Set binary value with TTL, returning True on success."""

    if _redis_client is None:
        return False

    try:
        await _redis_client.set(_key(key_name), value, ex=ttl_seconds)
        return True
    except Exception:
        logger.exception("Redis SET failed for key=%s", key_name)
        return False


async def get_int(key_name: str) -> int | None:
    """Return integer from cache when present and valid."""

    raw = await get_bytes(key_name)
    if raw is None:
        return None
    try:
        return int(raw.decode("utf-8"))
    except Exception:
        return None


async def set_int(key_name: str, value: int, ttl_seconds: int) -> bool:
    """Store integer in Redis with TTL."""

    return await set_bytes(key_name, str(value).encode("utf-8"), ttl_seconds)


async def acquire_lock(lock_name: str, token: str, ttl_seconds: int) -> bool:
    """Acquire a distributed lock using SET NX EX."""

    if _redis_client is None:
        return False

    try:
        result = await _redis_client.set(_key(lock_name), token, ex=ttl_seconds, nx=True)
    except Exception:
        logger.exception("Redis lock acquire failed for lock=%s", lock_name)
        return False

    return bool(result)


async def release_lock(lock_name: str, token: str) -> bool:
    """Release distributed lock only when token matches owner token."""

    if _redis_client is None:
        return False

    script = (
        "if redis.call('get', KEYS[1]) == ARGV[1] then "
        "return redis.call('del', KEYS[1]) else return 0 end"
    )
    try:
        result = await _redis_client.eval(script, 1, _key(lock_name), token)
    except Exception:
        logger.exception("Redis lock release failed for lock=%s", lock_name)
        return False

    return bool(result)


async def wait_for_bytes(key_name: str, timeout_seconds: float, interval_seconds: float = 0.05) -> bytes | None:
    """Poll cache for a key until timeout expires."""

    if timeout_seconds <= 0:
        return await get_bytes(key_name)

    deadline = asyncio.get_running_loop().time() + timeout_seconds
    while True:
        value = await get_bytes(key_name)
        if value is not None:
            return value

        if asyncio.get_running_loop().time() >= deadline:
            return None

        await asyncio.sleep(interval_seconds)
