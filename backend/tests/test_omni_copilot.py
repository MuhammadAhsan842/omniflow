"""Omni Copilot: unit tests for helpers + HTTP tests for /api/v1/omni/copilot/* routes."""

from __future__ import annotations

import asyncio
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import FastAPI
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from starlette.testclient import TestClient

from src.auth.deps import get_current_user
from src.auth.jwt import create_access_token
from src.auth.models import User
from src.db.base import Base
from src.db.session import get_db
from src.workflow.omni_copilot import (
    draft_workflow_from_description,
    meeting_notes_to_actions,
    summarize_text,
)
from src.workflow.omni_dsl import WorkflowGraph
from src.workflow.omni_routes import router as omni_router


def _import_all_models() -> None:
    from src.auth import models as _auth  # noqa: F401
    from src.agents import persistence as _persist  # noqa: F401
    from src.workflow import omni_models as _omni  # noqa: F401


@pytest.mark.asyncio
async def test_draft_workflow_from_description_offline_validates():
    with patch("src.workflow.omni_copilot.get_resolved_llm_backend", return_value="offline"):
        dsl = await draft_workflow_from_description(
            "When an invoice arrives, validate and route for approval."
        )
    WorkflowGraph.model_validate(dsl)
    assert dsl["entry"] in dsl["nodes"]
    assert "nodes" in dsl


@pytest.mark.asyncio
async def test_summarize_text_offline_returns_three_bullets():
    with patch("src.workflow.omni_copilot.get_resolved_llm_backend", return_value="offline"):
        bullets = await summarize_text("audit_trail", "Event A occurred.\nEvent B followed.")
    assert len(bullets) == 3


@pytest.mark.asyncio
async def test_meeting_notes_to_actions_offline_structure():
    with patch("src.workflow.omni_copilot.get_resolved_llm_backend", return_value="offline"):
        actions = await meeting_notes_to_actions(
            "We agreed to ship the milestone by Friday and follow up with legal."
        )
    assert isinstance(actions, list)
    assert len(actions) >= 1
    assert "title" in actions[0]


@pytest.fixture
def copilot_client(monkeypatch: pytest.MonkeyPatch):
    _import_all_models()
    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)

    async def _init_db() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with maker() as s:
            s.add(
                User(
                    id="u-copilot",
                    tenant_id="t1",
                    email="copilot@test.local",
                    hashed_password="x",
                    is_active=True,
                )
            )
            await s.commit()

    asyncio.run(_init_db())
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_db():
        async with maker() as session:
            yield session

    async def override_user():
        return {"user_id": "u-copilot", "tenant_id": "t1"}

    async def fake_perm(*_a, **_kw):
        return True

    import src.auth.deps as auth_deps

    monkeypatch.setattr(auth_deps, "has_permission", fake_perm)
    monkeypatch.setattr("src.workflow.omni_copilot.get_resolved_llm_backend", lambda: "offline")

    app = FastAPI()
    app.include_router(omni_router, prefix="/api/v1/omni")
    app.dependency_overrides[get_db] = override_db
    app.dependency_overrides[get_current_user] = override_user

    with TestClient(app, raise_server_exceptions=True) as client:
        yield client

    app.dependency_overrides.clear()


def test_http_copilot_draft_workflow(copilot_client: TestClient):
    r = copilot_client.post(
        "/api/v1/omni/copilot/draft-workflow",
        json={"description": "Route expenses over $500 to manager approval."},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "dsl" in data
    assert "note" in data
    assert "publish" in data["note"].lower() or "definitions" in data["note"].lower()
    WorkflowGraph.model_validate(data["dsl"])


def test_http_copilot_summarize(copilot_client: TestClient):
    r = copilot_client.post(
        "/api/v1/omni/copilot/summarize",
        json={
            "subject_type": "audit_trail",
            "raw_text": "User login at 10:00. Config change at 11:00. Deploy at noon.",
        },
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "bullets" in data
    assert isinstance(data["bullets"], list)
    assert len(data["bullets"]) == 3


def test_http_copilot_meeting_notes(copilot_client: TestClient):
    r = copilot_client.post(
        "/api/v1/omni/copilot/meeting-notes",
        json={
            "text": "Alice will own the CRM migration; Bob schedules training for next week.",
        },
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "action_items" in data
    assert isinstance(data["action_items"], list)


def test_http_copilot_nl_query(copilot_client: TestClient):
    r = copilot_client.post(
        "/api/v1/omni/copilot/nl-query",
        json={"query": "Show recent workflow runs for this tenant"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "rows" in data
    assert "structured_query" in data
    assert "row_count" in data
    assert data["structured_query"]["table"] == "omni_workflow_runs"


def test_http_copilot_nl_query_crm_not_internal_sql(copilot_client: TestClient):
    """External CRM questions must not be mapped to omni_workflow_runs."""
    r = copilot_client.post(
        "/api/v1/omni/copilot/nl-query",
        json={"query": "Query all company accounts from Twenty CRM"},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert data.get("source") == "crm_router"
    assert data.get("structured_query") is None
    assert data.get("row_count") == 0
    assert "notice" in data


def test_http_copilot_anomaly_scan(copilot_client: TestClient):
    r = copilot_client.post(
        "/api/v1/omni/copilot/anomaly-scan",
        json={"scope": "all", "window_days": 30},
    )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "flags" in data
    assert data.get("scope") == "all"
    assert data.get("window_days") == 30


@pytest.fixture
def copilot_app_superuser_db_no_jwt_super_flag(monkeypatch: pytest.MonkeyPatch):
    """DB is_superuser=True but access token omits is_superuser (stale token / claim drift)."""
    _import_all_models()
    import src.auth.deps as auth_deps

    engine = create_async_engine("sqlite+aiosqlite:///:memory:", future=True)

    async def _init_db() -> None:
        async with engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)
        maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
        async with maker() as s:
            s.add(
                User(
                    id="u-su",
                    tenant_id="t1",
                    email="su@test.local",
                    hashed_password="x",
                    is_active=True,
                    is_superuser=True,
                )
            )
            await s.commit()

    asyncio.run(_init_db())
    maker = async_sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)

    async def override_db():
        async with maker() as session:
            yield session

    monkeypatch.setattr(auth_deps, "has_permission", AsyncMock(return_value=False))
    monkeypatch.setattr("src.workflow.omni_copilot.get_resolved_llm_backend", lambda: "offline")

    app = FastAPI()
    app.include_router(omni_router, prefix="/api/v1/omni")
    app.dependency_overrides[get_db] = override_db
    token = create_access_token({"user_id": "u-su", "tenant_id": "t1"})
    yield app, token
    app.dependency_overrides.clear()


def test_copilot_draft_workflow_db_superuser_without_jwt_super_flag(
    copilot_app_superuser_db_no_jwt_super_flag,
):
    app, token = copilot_app_superuser_db_no_jwt_super_flag
    with TestClient(app, raise_server_exceptions=True) as client:
        r = client.post(
            "/api/v1/omni/copilot/draft-workflow",
            json={"description": "When a candidate is hired, notify HR and finance."},
            headers={"Authorization": f"Bearer {token}"},
        )
    assert r.status_code == 200, r.text
    data = r.json()
    assert "dsl" in data
    WorkflowGraph.model_validate(data["dsl"])
