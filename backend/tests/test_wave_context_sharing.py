"""Regression tests for the parallel-wave CRM data-sharing fix.

Bug: parallel agent steps in a wave (and steps in later waves) received only
a COUNT of the CRM rows a peer fetched — never the rows themselves. A scoring
or CFO-flagging step was asked to act on accounts it could not see, so it
returned needs_review / risk 0.8.

These tests assert the actual records now flow through every context channel:
  - _build_wave_shared_context  (planner_engine)  -> carries rows
  - _build_wave_shared_brief    (domain_runners)  -> renders rows
  - _build_step_results_brief   (domain_runners)  -> renders rows from prior steps
"""

from src.agents.planner_engine import _build_wave_shared_context
from src.agents.domain_runners import _build_wave_shared_brief, _build_step_results_brief


def _crm_step(step_id: str, rows):
    return {
        "step_id": step_id,
        "agent": "growth",
        "status": "success",
        "risk": 0.05,
        "output": "Queried Twenty CRM.",
        "metrics": {"crm_calls": float(len(rows))},
        "tool_trace": ["crm:twenty:query:ok=True"],
        "crm_results": rows,
    }


SAMPLE_ROWS = [
    {"name": "Stripe", "employees": 8000, "city": "San Francisco"},
    {"name": "Figma", "employees": 800, "city": "San Francisco"},
    {"name": "Notion", "employees": 400, "city": "San Francisco"},
]


def test_wave_shared_context_carries_actual_rows_not_just_count():
    wave_results = {"s2": _crm_step("s2", SAMPLE_ROWS)}
    ctx = _build_wave_shared_context(wave_results, exclude_step_id="s5")

    # The actual records must be present — not only the count.
    assert ctx["crm_rows_total"] == 3
    assert isinstance(ctx["crm_results"], list)
    assert len(ctx["crm_results"]) == 3
    assert {r["name"] for r in ctx["crm_results"]} == {"Stripe", "Figma", "Notion"}


def test_wave_shared_context_excludes_self():
    wave_results = {
        "s2": _crm_step("s2", SAMPLE_ROWS),
        "s5": _crm_step("s5", [{"name": "ShouldBeExcluded"}]),
    }
    ctx = _build_wave_shared_context(wave_results, exclude_step_id="s5")
    names = {r["name"] for r in ctx["crm_results"]}
    assert "ShouldBeExcluded" not in names
    assert "Stripe" in names


def test_wave_shared_brief_renders_records_for_the_agent():
    ctx = _build_wave_shared_context({"s2": _crm_step("s2", SAMPLE_ROWS)})
    brief = _build_wave_shared_brief(ctx)
    # A scoring agent must see the company names in its prompt context.
    assert "Stripe" in brief
    assert "Figma" in brief
    assert "do not re-query" in brief


def test_step_results_brief_renders_prior_step_records():
    # CRM query happened in an early step; a later-wave step must still see it.
    step_results = {
        "s1": {"step_id": "s1", "agent": "insight", "status": "success", "output": "framed"},
        "s2": _crm_step("s2", SAMPLE_ROWS),
    }
    brief = _build_step_results_brief(step_results)
    assert "Stripe" in brief
    assert "Notion" in brief
    assert "CRM records already fetched" in brief


def test_empty_inputs_stay_empty():
    assert _build_wave_shared_brief({}) == ""
    assert _build_step_results_brief({}) == ""
    ctx = _build_wave_shared_context({})
    assert ctx["crm_results"] == []
