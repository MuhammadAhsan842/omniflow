from __future__ import annotations

import time

from src.agents import job_queue


class _FakeRedis:
    def __init__(self) -> None:
        self.hashes: dict[str, dict[str, str]] = {}
        self.lists: dict[str, list[str]] = {}

    def hset(self, key: str, mapping=None, *args, **kwargs):
        cur = self.hashes.setdefault(key, {})
        if mapping:
            cur.update({str(k): str(v) for k, v in mapping.items()})
        return 1

    def hgetall(self, key: str):
        return dict(self.hashes.get(key, {}))

    def expire(self, key: str, ttl: int):
        return True

    def llen(self, key: str):
        return len(self.lists.get(key, []))


def test_worker_heartbeat_and_health(monkeypatch):
    r = _FakeRedis()
    monkeypatch.setattr(job_queue, "_r", lambda: r)
    ok = job_queue.heartbeat_worker(worker_id="w1", ttl_seconds=60)
    assert ok is True
    h = job_queue.worker_health(stale_after_seconds=120)
    assert h["ok"] is True
    assert h["worker_id"] == "w1"


def test_worker_health_stale(monkeypatch):
    r = _FakeRedis()
    old_ts = int(time.time()) - 999
    r.hset(job_queue.WORKER_HEARTBEAT_KEY, mapping={"worker_id": "w2", "last_seen_ts": str(old_ts)})
    monkeypatch.setattr(job_queue, "_r", lambda: r)
    h = job_queue.worker_health(stale_after_seconds=120)
    assert h["ok"] is False
    assert h["reason"] == "stale_heartbeat"
