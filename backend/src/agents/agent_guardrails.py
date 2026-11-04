"""Deterministic policy layer on top of LLM domain outputs (autonomy without blind trust).

PureLens retune: dollar-threshold escalation is replaced with an
adulteration-signal-count -> verdict-tier policy. Each specialist
(visual/geo/supplier/complaint) reports how many concrete signals it found in
its own `metrics['signal_count']`; this module aggregates those across the
run for the report/verify steps and derives a LOW/MEDIUM/HIGH/CRITICAL
verdict tier. HIGH escalates to `needs_review`, CRITICAL escalates to
`pending_review` — the same status vocabulary the existing engine already
gates HITL interrupts on, preserving the escalate-and-gate structure that
was here before.
"""

from __future__ import annotations

from typing import Any, Dict, List, Optional, Tuple

from src.agents.schemas import DomainAgentStructuredResponse
from src.config import settings

_SPECIALIST_AGENTS = ("visual", "geo", "supplier", "complaint")
_SYNTHESIS_AGENTS = ("report", "verify")

_STATUS_ORDER = {"success": 1, "needs_review": 2, "pending_review": 3, "failed": 4}

_TIER_RISK_FLOOR = {"LOW": 0.1, "MEDIUM": 0.35, "HIGH": 0.7, "CRITICAL": 0.9}


def _escalate_status(current: str, floor: str) -> str:
    return current if _STATUS_ORDER.get(current, 0) >= _STATUS_ORDER[floor] else floor


def _own_signal_count(structured: DomainAgentStructuredResponse) -> float:
    try:
        return max(0.0, float((structured.metrics or {}).get("signal_count", 0.0)))
    except (TypeError, ValueError):
        return 0.0


def _tier_for_signal_count(n: float) -> str:
    if n >= float(getattr(settings, "PURELENS_TIER_CRITICAL_MIN", 4.0)):
        return "CRITICAL"
    if n >= float(getattr(settings, "PURELENS_TIER_HIGH_MIN", 3.0)):
        return "HIGH"
    if n >= float(getattr(settings, "PURELENS_TIER_MEDIUM_MIN", 2.0)):
        return "MEDIUM"
    return "LOW"


def _aggregate_specialist_signals(ctx: Optional[Dict[str, Any]]) -> Tuple[float, Dict[str, float]]:
    """Sum metrics['signal_count'] across specialist steps already completed this run.

    A specialist that reported nothing (e.g. the Visual Inspector with no
    photo) simply contributes 0 — it never blocks the aggregate, it just
    doesn't add to it. This keeps a failed/unavailable specialist from
    stalling the case: the other specialists still carry the verdict.
    """
    step_results = (ctx or {}).get("step_results") if isinstance(ctx, dict) else None
    per_agent: Dict[str, float] = {}
    if not isinstance(step_results, dict):
        return 0.0, per_agent
    for res in step_results.values():
        if not isinstance(res, dict):
            continue
        ag = res.get("agent")
        if ag not in _SPECIALIST_AGENTS:
            continue
        metrics = res.get("metrics") or {}
        try:
            sc = float(metrics.get("signal_count", 0.0))
        except (TypeError, ValueError):
            sc = 0.0
        # A step can appear more than once across replay passes; keep the max.
        per_agent[ag] = max(per_agent.get(ag, 0.0), sc)
    return sum(per_agent.values()), per_agent


def verdict_tier_from_step_results(step_results: Optional[Dict[str, Any]]) -> str:
    """Public helper for HITL gating: prefer stamped report/verify tier, else signals."""
    if isinstance(step_results, dict):
        for res in step_results.values():
            if not isinstance(res, dict):
                continue
            vt = res.get("verdict_tier")
            if vt in ("LOW", "MEDIUM", "HIGH", "CRITICAL"):
                # Prefer the strongest stamped tier if multiple synthesis steps exist.
                if vt == "CRITICAL":
                    return "CRITICAL"
        for prefer in ("CRITICAL", "HIGH", "MEDIUM", "LOW"):
            for res in step_results.values():
                if isinstance(res, dict) and res.get("verdict_tier") == prefer:
                    return prefer
        total, _ = _aggregate_specialist_signals({"step_results": step_results})
        return _tier_for_signal_count(total)
    return "LOW"


def apply_domain_guardrails(
    agent: str,
    task: str,
    structured: DomainAgentStructuredResponse,
    ctx: Optional[Dict[str, Any]] = None,
) -> Tuple[DomainAgentStructuredResponse, List[str]]:
    """
    Mutate validated LLM output when policy requires human visibility or blocks
    unsafe auto-success. Returns (possibly updated structured, trace tokens
    for tool_trace).
    """
    traces: List[str] = []
    s = structured

    # --- Specialists: escalate on their OWN signal count, independent of the
    # case-level tier (keeps each specialist's audit-trail status honest even
    # before report/verify have run). ---
    if agent in _SPECIALIST_AGENTS:
        own = _own_signal_count(s)
        if own >= float(getattr(settings, "PURELENS_TIER_HIGH_MIN", 3.0)):
            traces.append(f"guardrail:{agent}:own_signals_high:{own:.0f}")
            s = s.model_copy(
                update={
                    "status": _escalate_status(s.status, "needs_review"),
                    "risk": max(s.risk, 0.7),
                    "thought": (s.thought or "")
                    + f"\n[GUARDRAIL] {own:.0f} signal(s) reported by this specialist alone.",
                }
            )
        elif own >= float(getattr(settings, "PURELENS_TIER_MEDIUM_MIN", 2.0)):
            traces.append(f"guardrail:{agent}:own_signals_medium:{own:.0f}")
            s = s.model_copy(update={"risk": max(s.risk, 0.4)})
        else:
            traces.append(f"guardrail:{agent}:own_signals_low:{own:.0f}")

    # --- Report / Verify: aggregate the case-level verdict tier from every
    # specialist step seen so far and stamp it on `verdict_tier`. This is the
    # ONLY place verdict_tier is set — agents are instructed never to set it
    # themselves. ---
    if agent in _SYNTHESIS_AGENTS:
        total, per_agent = _aggregate_specialist_signals(ctx)
        tier = _tier_for_signal_count(total)
        breakdown = ", ".join(f"{k}={v:.0f}" for k, v in sorted(per_agent.items())) or "no specialist data yet"
        traces.append(f"guardrail:verdict_tier:{tier.lower()}:signals={total:.0f}")
        new_status = s.status
        if tier == "CRITICAL":
            new_status = _escalate_status(s.status, "pending_review")
        elif tier == "HIGH":
            new_status = _escalate_status(s.status, "needs_review")
        s = s.model_copy(
            update={
                "status": new_status,
                "risk": max(s.risk, _TIER_RISK_FLOOR[tier]),
                "verdict_tier": tier,
                "thought": (s.thought or "")
                + f"\n[GUARDRAIL] Verdict tier {tier} from {total:.0f} aggregated signal(s) ({breakdown}).",
            }
        )
        # Clean cases must not look "broken" because Verify adversarially
        # invented a PARTIAL / needs_review status over a complete LOW dossier.
        if tier == "LOW" and s.status in ("needs_review", "pending_review"):
            traces.append("guardrail:low_tier_clamp_success")
            s = s.model_copy(
                update={
                    "status": "success",
                    "risk": min(s.risk, _TIER_RISK_FLOOR["LOW"]),
                    "thought": (s.thought or "")
                    + "\n[GUARDRAIL] LOW tier — clamped to success (no human gate required).",
                }
            )

    # --- Global: high model-reported risk always forces review, regardless
    # of role (unchanged from the pre-PureLens behaviour). ---
    # Exception: after LOW clamp above, do not re-escalate clean cases.
    high = float(getattr(settings, "AGENT_HIGH_RISK_SCORE", 0.72) or 0.72)
    if s.risk >= high and s.status == "success":
        if s.verdict_tier == "LOW":
            traces.append("guardrail:high_model_risk_skipped_low_tier")
        else:
            traces.append("guardrail:high_model_risk")
            s = s.model_copy(
                update={
                    "status": "needs_review",
                    "thought": (s.thought or "") + "\n[GUARDRAIL] High risk score → human review.",
                }
            )

    return s, traces
