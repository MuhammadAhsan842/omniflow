"""Durable Redis job queue for agent runs (worker pulls; API enqueues)."""

from __future__ import annotations

import json
import logging
import time
import uuid
from typing import Any, Dict, Optional

import redis

from src.config import settings

logger = logging.getLogger(__name__)

QUEUE_KEY = "omniflow:jobs:queue"
JOB_HASH_PREFIX = "omni:job:"
WORKER_HEARTBEAT_KEY = "omni:job:worker:heartbeat"


def _r() -> Optional[redis.Redis]:
    try:
        return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
    except Exception as e:
        logger.warning("job_queue redis: %s", e)
        return None


def enqueue_agent_run(
    *,
    tenant_id: str,
    user_id: str,
    goal: str,
    thread_id: Optional[str],
) -> Optional[str]:
    if not settings.AGENTS_JOB_QUEUE_ENABLED:
        return None
    r = _r()
    if r is None:
        return None
    job_id = str(uuid.uuid4())
    payload = {
        "job_id": job_id,
        "tenant_id": tenant_id,
        "user_id": user_id,
        "goal": goal,
        "thread_id": thread_id or "",
        "status": "queued",
    }
    try:
        r.hset(JOB_HASH_PREFIX + job_id, mapping=payload)
        r.expire(JOB_HASH_PREFIX + job_id, 86400 * 3)
        r.rpush(QUEUE_KEY, job_id)
        return job_id
    except Exception as e:
        logger.exception("enqueue_agent_run: %s", e)
        return None


def get_job(job_id: str) -> Optional[Dict[str, Any]]:
    r = _r()
    if r is None:
        return None
    try:
        data = r.hgetall(JOB_HASH_PREFIX + job_id)
        return dict(data) if data else None
    except Exception as e:
        logger.warning("get_job: %s", e)
        return None


def mark_job_running(job_id: str) -> None:
    r = _r()
    if r is None:
        return
    try:
        r.hset(JOB_HASH_PREFIX + job_id, "status", "running")
    except Exception:
        pass


def mark_job_done(job_id: str, result: Dict[str, Any]) -> None:
    r = _r()
    if r is None:
        return
    try:
        r.hset(
            JOB_HASH_PREFIX + job_id,
            mapping={
                "status": "completed",
                "result_json": json.dumps(result)[:1_500_000],
            },
        )
    except Exception as e:
        logger.warning("mark_job_done: %s", e)


def mark_job_failed(job_id: str, err: str) -> None:
    r = _r()
    if r is None:
        return
    try:
        r.hset(
            JOB_HASH_PREFIX + job_id,
            mapping={"status": "failed", "error": err[:8000]},
        )
    except Exception:
        pass


def blocking_pop_job(timeout: int = 5) -> Optional[str]:
    r = _r()
    if r is None:
        return None
    try:
        item = r.blpop(QUEUE_KEY, timeout=timeout)
        if item:
            return item[1]
    except Exception as e:
        logger.warning("blocking_pop_job: %s", e)
    return None


def queue_depth() -> Optional[int]:
    r = _r()
    if r is None:
        return None
    try:
        return int(r.llen(QUEUE_KEY))
    except Exception as e:
        logger.warning("queue_depth: %s", e)
        return None


def heartbeat_worker(*, worker_id: str, ttl_seconds: int = 90) -> bool:
    r = _r()
    if r is None:
        return False
    now = int(time.time())
    try:
        r.hset(
            WORKER_HEARTBEAT_KEY,
            mapping={
                "worker_id": worker_id,
                "last_seen_ts": str(now),
            },
        )
        r.expire(WORKER_HEARTBEAT_KEY, int(max(ttl_seconds, 30)))
        return True
    except Exception as e:
        logger.warning("heartbeat_worker: %s", e)
        return False


def worker_health(*, stale_after_seconds: int = 120) -> Dict[str, Any]:
    r = _r()
    if r is None:
        return {"ok": False, "reason": "redis_unavailable"}
    try:
        raw = r.hgetall(WORKER_HEARTBEAT_KEY)
        if not raw:
            return {"ok": False, "reason": "no_heartbeat"}
        now = int(time.time())
        last_seen = int(str(raw.get("last_seen_ts") or "0"))
        age = max(0, now - last_seen)
        return {
            "ok": age <= int(max(stale_after_seconds, 15)),
            "worker_id": raw.get("worker_id"),
            "last_seen_ts": last_seen,
            "age_seconds": age,
            "reason": "stale_heartbeat" if age > stale_after_seconds else "healthy",
        }
    except Exception as e:
        logger.warning("worker_health: %s", e)
        return {"ok": False, "reason": f"error:{type(e).__name__}"}
