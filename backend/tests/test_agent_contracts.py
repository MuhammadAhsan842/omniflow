"""Contract / schema regression tests for agent payloads (no API keys required)."""

import pytest

from src.agents.agent_guardrails import apply_domain_guardrails
from src.agents.schemas import (
    ACPStreamPayload,
    DomainAgentStructuredResponse,
    DomainAgentWebSynthesisResponse,
    JournalLine,
    PlanDAG,
    PlanStep,
)
from src.agents.acp_codec import payload_to_proto_bytes, proto_bytes_to_payload


def test_web_synthesis_response_minimal():
    r = DomainAgentWebSynthesisResponse(output="Final answer after web.")
    assert r.status == "success"
    assert r.risk == 0.05


def test_domain_response_web_searches_capped():
    r = DomainAgentStructuredResponse(
        output="ok",
        web_searches=["a", "b", "c", "d", "e", "should_drop"],
    )
    assert len(r.web_searches) == 5
    assert r.web_searches[-1] != "should_drop"


def test_plan_dag_roundtrip():
    p = PlanDAG(
        steps=[
            PlanStep(id="a", description="x", agent="insight", tool="planner", depends_on=[]),
            PlanStep(id="b", description="y", agent="talent", tool="executor", depends_on=["a"]),
        ]
    )
    assert len(p.step_by_id()) == 2


def test_plan_step_secondary_agents_dedupes_primary():
    s = PlanStep(
        id="m1",
        description="Cross-domain review",
        agent="growth",
        tool="executor",
        depends_on=["a"],
        secondary_agents=["finance", "growth"],
    )
    assert s.secondary_agents == ["finance"]


def test_merge_parallel_domain_results():
    from src.agents.planner_engine import merge_parallel_domain_results

    parts = [
        {
            "agent": "growth",
            "task": "t",
            "thought": "g",
            "output": "crm ok",
            "status": "success",
            "risk": 0.1,
            "actions": ["a1"],
            "tool_trace": ["t1"],
            "crm_results": [{"x": 1}],
        },
        {
            "agent": "finance",
            "task": "t",
            "thought": "f",
            "output": "balanced",
            "status": "needs_review",
            "risk": 0.4,
            "actions": ["a2"],
            "tool_trace": ["t2"],
            "crm_results": [],
        },
    ]
    m = merge_parallel_domain_results("s9", "growth", ["finance"], parts)
    assert m["step_id"] == "s9"
    assert m["status"] == "needs_review"
    assert m["risk"] == 0.4
    assert "growth" in m["output"] and "finance" in m["output"]
    assert len(m["delegation"]) == 2
    assert m.get("delegation_memory_outputs", {}).get("finance") == "balanced"


def test_guardrail_finance_journal_imbalance():
    s = DomainAgentStructuredResponse(
        output="post AR",
        journal_lines=[
            JournalLine(account="cash", debit=100.0, credit=0.0),
            JournalLine(account="revenue", debit=0.0, credit=50.0),
        ],
    )
    out, traces = apply_domain_guardrails("finance", "record payment", s)
    assert out.status == "needs_review"
    assert any("journal_imbalance" in t for t in traces)


def test_guardrail_finance_journal_balanced():
    s = DomainAgentStructuredResponse(
        output="balanced entry",
        journal_lines=[
            JournalLine(account="cash", debit=100.0, credit=0.0),
            JournalLine(account="revenue", debit=0.0, credit=100.0),
        ],
    )
    out, traces = apply_domain_guardrails("finance", "je", s)
    assert "guardrail:finance:journal_ok" in traces


def test_guardrail_market_outbound_channel():
    s = DomainAgentStructuredResponse(
        output="Ready to ship",
        proposed_outbound_channels=["mailchimp"],
    )
    out, traces = apply_domain_guardrails("market", "newsletter", s)
    assert out.status == "pending_review"
    assert "guardrail:market:outbound_hitl" in traces


def test_acp_stream_payload_proto_roundtrip():
    m = ACPStreamPayload(
        schema_version=2,
        msg_id="u1",
        sender="talent",
        receiver="insight",
        msg_type="result",
        content="hello",
        thought="t",
        ts="2026-01-01T00:00:00Z",
        meta={"k": 1},
        correlation_id="c1",
        thread_id="th1",
        tenant_id="ten1",
    )
    raw = payload_to_proto_bytes(m)
    back = proto_bytes_to_payload(raw)
    assert back.msg_id == m.msg_id
    assert back.tenant_id == "ten1"
    assert back.meta.get("k") == 1


@pytest.mark.asyncio
async def test_wave_context_replay_shares_peer_outputs(monkeypatch: pytest.MonkeyPatch):
    from src.agents.planner_engine import run_plan_dag

    async def fake_run_domain_agent(agent: str, task: str, ctx):
        step_results = ctx.get("step_results") or {}
        if agent == "growth":
            return {
                "agent": "growth",
                "task": task,
                "thought": "crm query done",
                "output": "crm rows loaded",
                "status": "success",
                "risk": 0.1,
                "actions": [],
                "metrics": {"accounts_scored": 0},
                "tool_trace": ["crm:query:ok=True"],
                "crm_results": [{"company": "Acme"}],
            }
        # Finance only succeeds if it can see growth output from same wave.
        seen_growth = "s_growth" in step_results
        return {
            "agent": "finance",
            "task": task,
            "thought": "used peer context" if seen_growth else "no peer context",
            "output": "flags computed" if seen_growth else "waiting for crm context",
            "status": "success" if seen_growth else "needs_review",
            "risk": 0.2,
            "actions": [],
            "metrics": {"cfo_signoff_flags": 1 if seen_growth else 0},
            "tool_trace": [],
            "crm_results": [],
        }

    monkeypatch.setattr("src.agents.planner_engine.run_domain_agent", fake_run_domain_agent)

    p = PlanDAG(
        steps=[
            PlanStep(id="s_growth", description="CRM query", agent="growth", tool="executor", depends_on=[]),
            PlanStep(id="s_fin", description="CFO checks", agent="finance", tool="checker", depends_on=[]),
        ]
    )

    res, pause = await run_plan_dag(
        p,
        "Review Acme pipeline",
        correlation_id="c1",
        thread_id="t1",
        tx_stage=lambda a, op, d: {"patch_id": "p1", "agent": a, "op": op, "data": d},
        hitl_pause=False,
    )
    assert pause is None
    assert res["s_fin"]["metrics"]["cfo_signoff_flags"] == 1
    assert res["s_fin"].get("planner_meta", {}).get("wave_context_replay") is True
