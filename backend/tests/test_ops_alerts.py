"""Operational alerts for Redis / LLM degradation."""

from __future__ import annotations

import pytest

from src.agents.ops_alerts import build_operational_alerts, redis_host_port_hint
from src.config import settings


def test_redis_host_hint_no_password() -> None:
    assert redis_host_port_hint("redis://localhost:6379/0") == "localhost:6379"


def test_alerts_redis_down(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OMNI_WAIT_EVENT_REDIS", True, raising=False)
    monkeypatch.setattr(settings, "REDIS_URL", "redis://127.0.0.1:6379")
    alerts = build_operational_alerts(redis_ok=False, resolved_llm_backend="openai")
    redis_a = next(a for a in alerts if a["code"] == "redis_unreachable")
    assert "remediation_commands" in redis_a
    assert any("docker compose" in c for c in redis_a["remediation_commands"])
    assert not any(a["code"] == "llm_offline" for a in alerts)


def test_alerts_llm_offline() -> None:
    alerts = build_operational_alerts(redis_ok=True, resolved_llm_backend="offline")
    llm_a = next(a for a in alerts if a["code"] == "llm_offline")
    assert "remediation_commands" in llm_a
    assert any("OPENAI_API_KEY" in c for c in llm_a["remediation_commands"])


def test_alerts_redis_not_probed_skips_redis(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OMNI_WAIT_EVENT_REDIS", True, raising=False)
    alerts = build_operational_alerts(redis_ok=None, resolved_llm_backend="openai")
    assert not any(a["code"] == "redis_unreachable" for a in alerts)


def test_alerts_workflows_table_missing() -> None:
    alerts = build_operational_alerts(
        redis_ok=True,
        resolved_llm_backend="openai",
        workflows_table_ok=False,
    )
    w = next(a for a in alerts if a["code"] == "workflows_table_missing")
    assert w["severity"] == "error"
    assert any("alembic upgrade head" in c for c in w["remediation_commands"])


def test_alerts_job_queue_worker_missing() -> None:
    alerts = build_operational_alerts(
        redis_ok=True,
        resolved_llm_backend="openai",
        job_queue_enabled=True,
        job_worker_ok=False,
    )
    j = next(a for a in alerts if a["code"] == "job_queue_worker_missing")
    assert j["severity"] == "warning"
