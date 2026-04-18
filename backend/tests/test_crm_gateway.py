from __future__ import annotations

import pytest

from src.agents.crm import gateway


class _FlakyProvider:
    provider_id = "rest"

    def __init__(self) -> None:
        self.calls = 0

    async def call(self, operation: str, payload: dict) -> dict:
        self.calls += 1
        if self.calls == 1:
            return {"ok": False, "status_code": 503, "error": "service unavailable"}
        return {"ok": True, "provider": "rest", "operation": operation, "payload": payload}


@pytest.mark.asyncio
async def test_dispatch_retries_transient_http_failure(monkeypatch: pytest.MonkeyPatch) -> None:
    p = _FlakyProvider()
    monkeypatch.setattr("src.agents.crm.gateway.build_registry", lambda: [p])
    monkeypatch.setattr("src.agents.crm.gateway.TwentyCRM", type("DummyTwenty", (), {}))
    out = await gateway.dispatch("rest", "query", {"path": "/x"})
    assert out["ok"] is True
    assert p.calls == 2
    assert out.get("meta", {}).get("retry_count") == 1


@pytest.mark.asyncio
async def test_dispatch_unknown_provider_has_error_type(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("src.agents.crm.gateway.build_registry", lambda: [])
    out = await gateway.dispatch("does-not-exist", "query", {})
    assert out["ok"] is False
    assert out.get("meta", {}).get("error_type") == "unknown_provider"
