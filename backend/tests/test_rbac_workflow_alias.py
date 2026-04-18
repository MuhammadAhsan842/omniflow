"""RBAC: workflow trigger implied by agents graph run (Copilot / Omni parity)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.auth.rbac import has_permission


@pytest.mark.asyncio
async def test_agents_graph_run_implies_workflow_trigger_create() -> None:
    db = AsyncMock()

    class _U:
        tenant_id = "t1"
        is_superuser = False

    async def getter(_model, uid: str):
        return _U() if uid == "u1" else None

    db.get = getter
    with patch("src.auth.rbac.get_user_permissions", new=AsyncMock(return_value=["agents:graph:run"])):
        assert await has_permission("u1", "t1", "workflow:trigger:create", db) is True
        assert await has_permission("u1", "t1", "workflow:trigger:delete", db) is False
