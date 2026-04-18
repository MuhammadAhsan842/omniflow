"""LangGraph HITL: LLM-powered plan → human gate (interrupt) → LLM execute.

Plan and execute nodes call the multi-backend LLM gateway (auto-resolves to
Ollama, OpenAI, Groq, or Anthropic).  Falls back to offline stubs when no
LLM is reachable.
"""

from __future__ import annotations

import asyncio
import logging
import uuid
from typing import Any, Dict, TypedDict

from langgraph.checkpoint.memory import MemorySaver
from langgraph.graph import END, StateGraph

logger = logging.getLogger(__name__)

_mem = MemorySaver()
_hitl_app = None


class HitlState(TypedDict, total=False):
    goal: str
    plan: str
    human_decision: str
    step: str
    outcome: str
    execution_result: str
    llm_backend: str


def _llm_chat_sync(messages: list[dict[str, Any]], max_tokens: int = 2048) -> str:
    """Run chat_completion synchronously."""
    from src.agents.llm_gateway import _chat_completion_sync

    return _chat_completion_sync(messages, max_tokens=max_tokens)


def _get_backend() -> str:
    from src.agents.llm_gateway import get_resolved_llm_backend
    return get_resolved_llm_backend()


def _node_plan(state: HitlState) -> HitlState:
    """Generate a detailed action plan from the goal using the LLM."""
    goal = (state.get("goal") or "")[:4000]
    backend = _get_backend()
    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert planning assistant. Given the user's goal, "
                "create a detailed, actionable plan. The plan will be reviewed "
                "by a human before execution. Output a clear numbered list of "
                "steps with expected outcomes. Be specific and practical."
            ),
        },
        {
            "role": "user",
            "content": f"Create a detailed execution plan for:\n\n{goal}",
        },
    ]
    try:
        plan_text = _llm_chat_sync(messages, max_tokens=2048)
        if not plan_text.strip():
            raise ValueError("Empty LLM response")
        return {
            "plan": plan_text,
            "step": "planned",
            "llm_backend": backend,
        }
    except Exception as e:
        logger.warning("HITL plan node LLM failed (%s); using offline stub", e)
        return {
            "plan": f"[offline] Plan for: {goal[:800]}",
            "step": "planned",
            "llm_backend": "offline",
        }


def _node_human_gate(state: HitlState) -> HitlState:
    """Human approval gate — no LLM call, just processes the decision."""
    d = (state.get("human_decision") or "pending").strip()[:256]
    return {"step": f"human_{d}", "outcome": f"gate:{d}"}


def _node_execute(state: HitlState) -> HitlState:
    """Execute the approved plan using the LLM."""
    d = (state.get("human_decision") or "").lower()
    if d.startswith("reject"):
        return {
            "step": "aborted",
            "outcome": f"{state.get('outcome', '')}|aborted",
            "execution_result": "Plan was rejected by human reviewer.",
        }

    plan = (state.get("plan") or "")[:4000]
    goal = (state.get("goal") or "")[:2000]
    backend = _get_backend()
    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert execution assistant. A human has approved the "
                "following plan. Execute each step by reasoning through it and "
                "producing concrete results, analysis, or recommendations. "
                "Be thorough and provide actionable output."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Original goal: {goal}\n\n"
                f"Approved plan:\n{plan}\n\n"
                "Execute each step and provide the results."
            ),
        },
    ]
    try:
        exec_text = _llm_chat_sync(messages, max_tokens=3072)
        if not exec_text.strip():
            raise ValueError("Empty LLM response")
        return {
            "step": "executed",
            "outcome": f"{state.get('outcome', '')}|exec:done",
            "execution_result": exec_text,
            "llm_backend": backend,
        }
    except Exception as e:
        logger.warning("HITL exec node LLM failed (%s); using offline stub", e)
        return {
            "step": "executed",
            "outcome": f"{state.get('outcome', '')}|exec:offline",
            "execution_result": f"[offline] Execution stub for plan: {plan[:500]}",
            "llm_backend": "offline",
        }


def _compile_hitl():
    g = StateGraph(HitlState)
    g.add_node("plan_step", _node_plan)
    g.add_node("human_gate_step", _node_human_gate)
    g.add_node("exec_step", _node_execute)
    g.set_entry_point("plan_step")
    g.add_edge("plan_step", "human_gate_step")
    g.add_edge("human_gate_step", "exec_step")
    g.add_edge("exec_step", END)
    return g.compile(checkpointer=_mem, interrupt_before=["human_gate_step"])


def get_hitl_app():
    global _hitl_app
    if _hitl_app is None:
        _hitl_app = _compile_hitl()
    return _hitl_app


def hitl_start(*, goal: str, thread_id: str | None) -> Dict[str, Any]:
    tid = (thread_id or "").strip() or str(uuid.uuid4())
    app = get_hitl_app()
    cfg = {"configurable": {"thread_id": tid}}
    state = app.invoke({"goal": goal}, cfg)
    return {
        "thread_id": tid,
        "status": "awaiting_human",
        "llm_backend": state.get("llm_backend", "unknown"),
        "state": dict(state),
    }


def hitl_resume(*, thread_id: str, approved: bool, note: str | None = None) -> Dict[str, Any]:
    app = get_hitl_app()
    cfg = {"configurable": {"thread_id": thread_id}}
    decision = "approve" if approved else "reject"
    if note:
        decision = f"{decision}:{note[:200]}"
    # langgraph 0.0.x: pass a partial state update (not ``langgraph.types.Command``, unavailable in 0.0.39).
    state = app.invoke({"human_decision": decision}, cfg)
    step = state.get("step")
    st = "completed" if step == "executed" else "aborted" if step == "aborted" else "unknown"
    return {
        "thread_id": thread_id,
        "status": st,
        "llm_backend": state.get("llm_backend", "unknown"),
        "state": dict(state),
    }
