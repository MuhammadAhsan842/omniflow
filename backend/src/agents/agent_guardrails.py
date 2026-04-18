"""Deterministic policy layer on top of LLM domain outputs (autonomy without blind trust)."""

from __future__ import annotations

import re
from typing import List, Tuple

from src.agents.schemas import DomainAgentStructuredResponse, JournalLine
from src.config import settings


def _journal_balanced(lines: List[JournalLine]) -> Tuple[bool, str]:
    if not lines:
        return True, "no_lines"
    deb = sum(float(l.debit) for l in lines)
    cr = sum(float(l.credit) for l in lines)
    # pennies tolerance
    ok = abs(deb - cr) < 0.02
    return ok, f"debits={deb:.2f} credits={cr:.2f}"


def _escalate_status(current: str, floor: str) -> str:
    order = {"success": 1, "needs_review": 2, "pending_review": 3, "failed": 4}
    return current if order.get(current, 0) >= order[floor] else floor


_OUTBOUND_RE = re.compile(
    r"\b(send|blast|broadcast|mailchimp|campaign\s*send|schedule\s*send|"
    r"publish\s*live|post\s*to\s*slack|slack\s*#|mass\s*email|newsletter)\b",
    re.I,
)


def _mentions_outbound(text: str, channels: List[str]) -> bool:
    if channels:
        return True
    return bool(_OUTBOUND_RE.search(text))


def _screening_task(task: str) -> bool:
    t = task.lower()
    return any(
        w in t
        for w in (
            "screen",
            "candidate",
            "resume",
            "interview",
            "hire",
            "onboard",
            "offboard",
            "recruit",
        )
    )


def apply_domain_guardrails(
    agent: str,
    task: str,
    structured: DomainAgentStructuredResponse,
) -> Tuple[DomainAgentStructuredResponse, List[str]]:
    """
    Mutate validated LLM output when policy requires human visibility or blocks unsafe auto-success.
    Returns (possibly updated structured, trace tokens for tool_trace).
    """
    traces: List[str] = []
    s = structured

    # --- Finance: double-entry integrity ---
    if agent == "finance" and s.journal_lines:
        ok, detail = _journal_balanced(s.journal_lines)
        if not ok:
            traces.append("guardrail:finance:journal_imbalance")
            s = s.model_copy(
                update={
                    "status": "needs_review",
                    "risk": max(s.risk, 0.9),
                    "thought": (s.thought or "")
                    + f"\n[GUARDRAIL] Journal does not balance ({detail}); cannot auto-approve.",
                }
            )
        else:
            traces.append("guardrail:finance:journal_ok")

    # --- Dollar exposure → escalation ---
    cap = float(getattr(settings, "AGENT_AUTO_APPROVE_MAX_USD", 10_000.0) or 0.0)
    exp = s.monetary_exposure_usd
    if exp is not None and exp > cap and cap > 0:
        traces.append("guardrail:monetary_threshold")
        s = s.model_copy(
            update={
                "status": _escalate_status(s.status, "needs_review"),
                "risk": max(s.risk, min(0.95, 0.5 + min(exp / max(cap, 1.0), 3.0) * 0.1)),
                "thought": (s.thought or "")
                + f"\n[GUARDRAIL] Exposure ${exp:,.2f} exceeds auto-approve cap ${cap:,.2f}.",
            }
        )

    # --- Market: any outbound / send path → human gate ---
    blob = f"{s.output}\n" + "\n".join(s.actions or [])
    if agent == "market" and _mentions_outbound(blob, s.proposed_outbound_channels):
        traces.append("guardrail:market:outbound_hitl")
        s = s.model_copy(
            update={
                "status": _escalate_status(s.status, "pending_review"),
                "risk": max(s.risk, 0.55),
                "thought": (s.thought or "")
                + "\n[GUARDRAIL] Outbound/campaign action requires human approval before send.",
            }
        )

    # --- Talent: screening / lifecycle → document fairness ---
    if agent == "talent" and _screening_task(task):
        fn = (s.fairness_notes or "").strip()
        if s.status == "success" and len(fn) < 16:
            traces.append("guardrail:talent:fairness_doc")
            s = s.model_copy(
                update={
                    "status": "needs_review",
                    "risk": max(s.risk, 0.35),
                    "thought": (s.thought or "")
                    + "\n[GUARDRAIL] Add fairness_notes (bias controls, job-related criteria only).",
                }
            )

    # --- Insight: never claim autonomous commit at max confidence ---
    if agent == "insight" and s.status == "success" and s.risk < 0.02 and s.monetary_exposure_usd is not None:
        traces.append("guardrail:insight:risk_floor")
        s = s.model_copy(update={"risk": max(s.risk, 0.08)})

    high = float(getattr(settings, "AGENT_HIGH_RISK_SCORE", 0.72) or 0.72)
    if s.risk >= high and s.status == "success":
        traces.append("guardrail:high_model_risk")
        s = s.model_copy(
            update={
                "status": "needs_review",
                "thought": (s.thought or "") + "\n[GUARDRAIL] High risk score → human review.",
            }
        )

    return s, traces
