"""Tests for dashboard schema snapshot / data_plane helpers."""

import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from src.modules.dashboard.schema_snapshot import (
    build_data_plane_payload,
    take_schema_snapshot,
)


def test_build_data_plane_all_segments_ok():
    snap = {
        "ok": True,
        "tables": {n: True for n in ("jobs", "candidates", "invoices", "workflows", "activity_logs")},
        "missing": [],
        "readiness": {
            "talent_metrics": True,
            "finance_metrics": True,
            "workflow_kpis": True,
            "activity_counters": True,
        },
        "overall_signal": "high",
    }
    dp = build_data_plane_payload(
        snap,
        workflow_attempted=True,
        workflow_ok=True,
        activity_attempted=True,
        activity_ok=True,
        observability_events=[],
    )
    assert dp["overall_signal"] == "high"
    assert dp["segments"]["workflow_counters"]["status"] == "ok"
    assert dp["segments"]["activity_counters"]["status"] == "ok"
    assert dp["segments"]["delta_windows"]["status"] == "ok"


def test_build_data_plane_workflow_schema_missing():
    snap = {
        "ok": True,
        "tables": {"workflows": False},
        "missing": ["workflows"],
        "readiness": {
            "talent_metrics": False,
            "finance_metrics": False,
            "workflow_kpis": False,
            "activity_counters": False,
        },
        "overall_signal": "low",
    }
    dp = build_data_plane_payload(
        snap,
        workflow_attempted=False,
        workflow_ok=False,
        activity_attempted=False,
        activity_ok=False,
        observability_events=["workflow.schema_missing"],
    )
    assert dp["segments"]["workflow_counters"]["status"] == "unavailable"
    assert "workflows" in (dp["segments"]["workflow_counters"]["detail"] or "")


@pytest.mark.asyncio
async def test_take_schema_snapshot_sqlite_partial_tables():
    # StaticPool so :memory: is shared across connections used by run_sync / pool.
    engine = create_async_engine(
        "sqlite+aiosqlite:///:memory:",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    async with engine.begin() as conn:
        await conn.execute(text("CREATE TABLE jobs (id INTEGER PRIMARY KEY)"))
        await conn.execute(text("CREATE TABLE candidates (id INTEGER PRIMARY KEY)"))

    factory = sessionmaker(engine, class_=AsyncSession, expire_on_commit=False)
    async with factory() as session:
        snap = await take_schema_snapshot(session)

    assert snap["ok"] is True
    assert snap["tables"]["jobs"] is True
    assert snap["tables"]["candidates"] is True
    assert snap["tables"]["workflows"] is False
    assert "workflows" in snap["missing"]
    assert snap["readiness"]["talent_metrics"] is True
    assert snap["readiness"]["workflow_kpis"] is False

    await engine.dispose()
