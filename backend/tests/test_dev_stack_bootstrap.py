"""Dev stack bootstrap (opt-in docker compose) — skip paths only."""

from __future__ import annotations

import pytest

from src.agents import dev_stack_bootstrap as dsb
from src.config import settings


@pytest.mark.asyncio
async def test_auto_start_skipped_when_disabled(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OMNI_DEV_STACK_AUTO_START", False, raising=False)
    await dsb.try_auto_start_dev_stack()
    out = dsb.get_last_dev_stack_bootstrap()
    assert out["ran"] is False
    assert "OMNI_DEV_STACK_AUTO_START=false" in (out.get("skipped_reason") or "")


@pytest.mark.asyncio
async def test_auto_start_skipped_without_debug(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(settings, "OMNI_DEV_STACK_AUTO_START", True, raising=False)
    monkeypatch.setattr(settings, "OMNI_DEV_STACK_AUTO_START_IGNORE_DEBUG", False, raising=False)
    monkeypatch.setattr(settings, "DEBUG", False, raising=False)
    await dsb.try_auto_start_dev_stack()
    out = dsb.get_last_dev_stack_bootstrap()
    assert out["ran"] is False
    assert "DEBUG=false" in (out.get("skipped_reason") or "")
