"""
Distributed wait/signal for Omni `wait_event` nodes.

- **Redis** (LPUSH + BRPOP): works across workers and processes.
- **In-process asyncio.Event**: fallback when Redis is down or disabled.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Dict, Optional

logger = logging.getLogger(__name__)

_GLOBAL_EVENTS: Dict[str, asyncio.Event] = {}
_async_redis = None


def _local_event(key: str) -> asyncio.Event:
    if key not in _GLOBAL_EVENTS:
        _GLOBAL_EVENTS[key] = asyncio.Event()
    return _GLOBAL_EVENTS[key]


def redis_wait_key(tenant_id: str, event_key: str) -> str:
    return f"omni:wait:{tenant_id}:{event_key}"


async def get_async_redis():
    """Lazy singleton for redis.asyncio (redis>=4.2)."""
    global _async_redis
    if _async_redis is None:
        import redis.asyncio as redis

        from src.config import settings

        _async_redis = redis.from_url(
            settings.REDIS_URL,
            decode_responses=True,
            socket_connect_timeout=1.5,
            socket_timeout=3.0,
        )
    return _async_redis


async def close_async_redis() -> None:
    global _async_redis
    if _async_redis is not None:
        try:
            await _async_redis.aclose()
        except Exception as e:
            logger.debug("redis aclose: %s", e)
        _async_redis = None


async def redis_ping_ok(timeout_s: float = 0.5) -> bool:
    try:
        r = await get_async_redis()
        await asyncio.wait_for(r.ping(), timeout=timeout_s)
        return True
    except Exception:
        return False


async def _wait_redis(tenant_id: str, event_key: str, timeout_s: float) -> bool:
    """True if a signal arrived before timeout."""
    r = await get_async_redis()
    key = redis_wait_key(tenant_id, event_key)
    t = int(max(1, min(float(timeout_s), 86400.0)))
    try:
        out = await r.brpop([key], timeout=t)
        return out is not None
    except Exception as e:
        logger.warning("BRPOP failed: %s", e)
        await close_async_redis()
        raise


async def _wait_memory(event_key: str, timeout_s: float) -> bool:
    ev = _local_event(event_key)
    if ev.is_set():
        ev.clear()
    try:
        await asyncio.wait_for(ev.wait(), timeout=timeout_s)
        ev.clear()
        return True
    except asyncio.TimeoutError:
        return False


async def wait_for_external_signal(
    tenant_id: str,
    event_key: str,
    timeout_s: float,
    *,
    prefer_redis: bool,
) -> bool:
    """
    Block until signal or timeout. Returns True if signal received.
    """
    if prefer_redis:
        try:
            return await _wait_redis(tenant_id, event_key, timeout_s)
        except Exception:
            logger.info("Falling back to in-memory wait for key=%s", event_key)
    return await _wait_memory(event_key, timeout_s)


async def signal_external_event(tenant_id: str, event_key: str) -> None:
    """
    Wake waiters: Redis LPUSH + local asyncio.Event (same-process fast path).
    """
    _local_event(event_key).set()
    try:
        r = await get_async_redis()
        await r.lpush(redis_wait_key(tenant_id, event_key), "1")
    except Exception as e:
        logger.debug("Redis signal skipped (local only): %s", e)
        await close_async_redis()


def signal_local_only(event_key: str) -> None:
    """Backward compat: same-process only."""
    _local_event(event_key).set()
