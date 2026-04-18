from __future__ import annotations

import pytest

from src.agents.dataops_pandas import run_pandas_sandbox
from src.agents.dataops_pipeline import run_dataops_self_verify


@pytest.mark.asyncio
async def test_dataops_self_verify_supports_safe_builtins_and_sample_names(monkeypatch: pytest.MonkeyPatch):
    monkeypatch.setattr("src.agents.dataops_pipeline.get_resolved_llm_backend", lambda: "offline")
    out = await run_dataops_self_verify(
        plan_text="Sum all ARR values",
        python_expr="sum(arr_values)",
        sample_data={"arr_values": [10, 20, 30]},
    )
    assert out["ok"] is True
    assert out["execute_result"] == 60
    assert out["verification"]["pass"] is True


@pytest.mark.asyncio
async def test_pandas_sandbox_invalid_source_returns_structured_validation_error():
    out = await run_pandas_sandbox(
        transform_source="print('no transform function')",
        rows=[{"x": 1}],
        timeout_sec=3.0,
    )
    assert out["ok"] is False
    assert out.get("phase") == "validate"
    assert "transform" in out.get("error", "").lower()
