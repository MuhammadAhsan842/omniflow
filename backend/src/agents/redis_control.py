"""Redis-backed rate limits and idempotent run deduplication."""

from __future__ import annotations

import json
import logging
import time
from typing import Any, Dict, Optional

import redis

from src.config import settings

logger = logging.getLogger(__name__)


def _r() -> Optional[redis.Redis]:
    try:
        return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
    except Exception as e:
        logger.debug("redis_control: %s", e)
        return None


def rate_limit_allow(tenant_id: str, user_id: str, limit_per_minute: int) -> bool:
    """Sliding minute window via INCR + TTL ~65s."""
    if limit_per_minute <= 0:
        return True
    r = _r()
    if r is None:
        return True
    now = int(time.time())
    window = now // 60
    key = f"omni:rl:{tenant_id}:{user_id}:{window}"
    try:
        n = r.incr(key)
        if n == 1:
            r.expire(key, 65)
        return n <= limit_per_minute
    except Exception as e:
        logger.warning("rate_limit_allow: %s", e)
        return True


def idempotency_get(tenant_id: str, key: str) -> Optional[Dict[str, Any]]:
    r = _r()
    if r is None or not key:
        return None
    try:
        raw = r.get(f"omni:idemp:{tenant_id}:{key}")
        if raw:
            return json.loads(raw)
    except Exception as e:
        logger.warning("idempotency_get: %s", e)
    return None


def idempotency_set(tenant_id: str, key: str, payload: Dict[str, Any]) -> None:
    r = _r()
    if r is None or not key:
        return
    try:
        r.setex(
            f"omni:idemp:{tenant_id}:{key}",
            settings.AGENTS_IDEMPOTENCY_TTL_SECONDS,
            json.dumps(payload),
        )
    except Exception as e:
        logger.warning("idempotency_set: %s", e)
