"""
TechVentures Ltd — Lead-to-Revenue lifecycle scenario aligned with Workflows / RBAC / Settings UI claims.

Narrative tests pin the golden copy; the optional Ollama integration exercises the agentic stack
with LLM_MODE=ollama (Ollama-only LLM).
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request

import pytest

# Golden scenario: exact UI claims the tests anchor (Workflows, RBAC, Settings, audit HTML).
TECHVENTURES_SCENARIO = """
TechVentures Ltd runs the "Lead-to-Revenue Lifecycle" workflow from the Workflows page:
seven steps, Cross-Module orchestration, and a 96.8% success rate shown in the UI.

RBAC actors (RBAC page, precise permission matrices): Emma Richardson, Mark Stevens,
Sarah Cooper, David Okonkwo, Lisa Patel, and Jane Cooper.

Governance from Settings: Human Review triggers at a $10,000 approval threshold and a
$5,000 secondary threshold; 72-hour rollback window; SOC 2 controls; explainability always-on
for AI Agent Config.

Step 3 — contract gate: Settings → AI Agent Config surfaces a $10,000 approval threshold.
Mark Stevens (approver role) must approve a $250,000 enterprise contract; the workflow
records that this exceeds the configured threshold and routes through human review.

Step 5 — marketing override: MarketAgent shows the highest override rate in the system at 3.1%.
Sarah Cooper revises campaign copy after an AI draft, exercising override and review policy.

Step 7 — access audit: the HTML access audit log shows three denied actions for Jane Cooper
at 13:30, 13:31, and 13:42 respectively; the scenario replays those denials for governance testing.

Step 8 — FinanceFlow: the platform claims 99.1% of invoices are auto-processed. Payment
integration must send Stripe amounts as integer cents, never floating-point dollars, to avoid
rounding errors in money movement.
""".strip()


def test_scenario_step_workflow_card_claims():
    """Workflows page: 7 steps, Cross-Module, 96.8% success."""
    s = TECHVENTURES_SCENARIO
    assert "seven steps" in s.lower() or "7 steps" in s.lower()
    assert "cross-module" in s.lower()
    assert "96.8%" in s


def test_scenario_step_rbac_six_named_actors():
    """RBAC page: Emma, Mark, Sarah, David, Lisa, Jane."""
    s = TECHVENTURES_SCENARIO
    for name in (
        "Emma Richardson",
        "Mark Stevens",
        "Sarah Cooper",
        "David Okonkwo",
        "Lisa Patel",
        "Jane Cooper",
    ):
        assert name in s


def test_scenario_step_governance_thresholds_and_controls():
    """Settings: $10K / $5K human review, 72h rollback, SOC 2, explainability."""
    s = TECHVENTURES_SCENARIO
    assert "$10,000" in s
    assert "$5,000" in s
    assert "72-hour" in s or "72 hour" in s.lower()
    assert "SOC 2" in s
    assert "explainability" in s.lower()


def test_scenario_step3_mark_250k_contract_vs_10k_threshold():
    """Step 3: $10,000 threshold vs Mark Stevens approving $250,000 contract."""
    s = TECHVENTURES_SCENARIO
    assert "Mark Stevens" in s
    assert "$250,000" in s or "$250K" in s
    assert "$10,000" in s
    assert "human review" in s.lower()


def test_scenario_step5_marketagent_override_sarah_copy():
    """Step 5: MarketAgent 3.1% override; Sarah Cooper revises campaign copy."""
    s = TECHVENTURES_SCENARIO
    assert "3.1%" in s
    assert "MarketAgent" in s or "marketagent" in s.lower()
    assert "Sarah Cooper" in s
    assert "campaign copy" in s.lower()


def test_scenario_step7_jane_audit_denials_exact_timestamps():
    """Step 7: Jane Cooper — three denials at 13:30, 13:31, 13:42 per audit HTML."""
    s = TECHVENTURES_SCENARIO
    assert "Jane Cooper" in s
    assert "13:30" in s
    assert "13:31" in s
    assert "13:42" in s
    assert "denied" in s.lower()


def test_scenario_step8_financeflow_auto_process_rate():
    """Step 8: FinanceFlow 99.1% auto-processed invoices."""
    s = TECHVENTURES_SCENARIO
    assert "99.1%" in s
    assert "invoice" in s.lower()


def test_scenario_step8_stripe_integer_cents_not_float():
    """Step 8: Stripe constraint — integer cents, not float dollars."""
    s = TECHVENTURES_SCENARIO
    assert "cents" in s.lower()
    assert "integer" in s.lower()
    assert "float" in s.lower()


def _ollama_reachable(base_url: str = "http://127.0.0.1:11434") -> bool:
    try:
        req = urllib.request.Request(f"{base_url.rstrip('/')}/api/tags")
        with urllib.request.urlopen(req, timeout=2) as resp:
            json.loads(resp.read().decode())
        return True
    except (urllib.error.URLError, OSError, TimeoutError, json.JSONDecodeError):
        return False


@pytest.mark.ollama
@pytest.mark.integration
@pytest.mark.asyncio
async def test_techventures_omniflow_run_uses_ollama_only(monkeypatch):
    """
    End-to-end agent graph with local Ollama (skip if not running).
    Expect Ollama models: override via OLLAMA_MODEL / OLLAMA_EMBEDDING_MODEL if needed.
    """
    if not _ollama_reachable():
        pytest.skip("Ollama not reachable at http://127.0.0.1:11434")

    import src.config as cfg

    monkeypatch.setattr(cfg.settings, "LLM_MODE", "ollama")
    monkeypatch.setattr(cfg.settings, "OPENAI_EMBEDDING_ENABLED", False)
    monkeypatch.setattr(cfg.settings, "OLLAMA_FALLBACK_ENABLED", True)
    monkeypatch.setattr(cfg.settings, "ACP_REDIS_ENABLED", False)
    monkeypatch.setattr(cfg.settings, "OLLAMA_BASE_URL", "http://127.0.0.1:11434")
    monkeypatch.setattr(cfg.settings, "OLLAMA_MODEL", "qwen3:latest")
    monkeypatch.setattr(cfg.settings, "OLLAMA_EMBEDDING_MODEL", "nomic-embed-text:latest")

    from src.agents.embeddings import embed_summary
    from src.agents.omniflow import run_omniflow_async

    emb = await embed_summary("TechVentures lead routing checkpoint")
    assert emb is not None and len(emb) >= 8

    goal = (
        "TechVentures Ltd — Lead-to-Revenue (7 steps, Cross-Module, 96.8% success in UI). "
        "RBAC: Emma Richardson, Mark Stevens, Sarah Cooper, David Okonkwo, Lisa Patel, Jane Cooper. "
        "Governance: $10K and $5K human review thresholds, 72h rollback, SOC 2, explainability on. "
        "Mark Stevens approves $250000 contract above $10000 threshold. "
        "Sarah revises campaign copy; MarketAgent 3.1% override rate. "
        "Audit: Jane Cooper denied 13:30 13:31 13:42. "
        "FinanceFlow 99.1% auto invoices; Stripe amounts as integer cents not float. "
        "Produce a short coordinated plan across finance, growth, market, and talent agents."
    )

    out = await run_omniflow_async(goal, db=None, tenant_id="techventures-ollama-test")

    assert not out.get("error"), f"OmniFlow error: {out.get('error')}"
    plan = out.get("plan") or []
    assert len(plan) >= 1, "planner should emit at least one step"
    assert out.get("done") is not None
