"""LangGraph runtime — LLM-powered state graph (plan → execute → verify).

Each node calls the multi-backend LLM gateway (auto-resolves to Ollama, OpenAI,
Groq, or Anthropic based on config / available API keys).  Falls back to offline
stubs when no LLM is reachable.
"""

from __future__ import annotations

import asyncio
import logging
from typing import Any, Dict, TypedDict

from langgraph.graph import END, StateGraph

logger = logging.getLogger(__name__)


class _LGState(TypedDict, total=False):
    message: str
    step: str
    output: str
    plan: str
    execution_result: str
    verification: str
    llm_backend: str


def _llm_chat_sync(messages: list[dict[str, Any]], max_tokens: int = 2048) -> str:
    """Run chat_completion synchronously."""
    from src.agents.llm_gateway import _chat_completion_sync

    return _chat_completion_sync(messages, max_tokens=max_tokens)


def _get_backend() -> str:
    from src.agents.llm_gateway import get_resolved_llm_backend
    return get_resolved_llm_backend()


def _node_plan(state: _LGState) -> _LGState:
    """Generate an action plan from the user message using the LLM."""
    user_msg = (state.get("message") or "")[:4000]
    backend = _get_backend()
    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert planning assistant. Given the user's request, "
                "create a clear, actionable step-by-step plan. Output a concise "
                "numbered list of steps to achieve the goal. Be specific and practical."
            ),
        },
        {
            "role": "user",
            "content": f"Create a detailed plan for the following goal:\n\n{user_msg}",
        },
    ]
    try:
        plan_text = _llm_chat_sync(messages, max_tokens=2048)
        if not plan_text.strip():
            raise ValueError("Empty LLM response")
        return {
            "step": "planned",
            "plan": plan_text,
            "output": f"plan_generated",
            "llm_backend": backend,
        }
    except Exception as e:
        logger.exception("LangGraph plan node LLM failed (%s); using offline stub", e)
        return {
            "step": "planned",
            "plan": f"[offline] Plan for: {user_msg[:800]}",
            "output": "plan_generated:offline",
            "llm_backend": "offline",
        }


def _node_exec(state: _LGState) -> _LGState:
    """Execute the plan using the LLM to reason through each step."""
    plan = (state.get("plan") or "")[:4000]
    user_msg = (state.get("message") or "")[:2000]
    backend = _get_backend()
    messages = [
        {
            "role": "system",
            "content": (
                "You are an expert execution assistant. You are given a plan that was "
                "created for a user's goal. Execute each step of the plan by reasoning "
                "through it and producing concrete results, analysis, or recommendations. "
                "Be thorough and provide actionable output."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Original goal: {user_msg}\n\n"
                f"Plan to execute:\n{plan}\n\n"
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
            "execution_result": exec_text,
            "output": f"{state.get('output', '')}|executed",
            "llm_backend": backend,
        }
    except Exception as e:
        logger.exception("LangGraph exec node LLM failed (%s); using offline stub", e)
        return {
            "step": "executed",
            "execution_result": f"[offline] Execution stub for plan: {plan[:500]}",
            "output": f"{state.get('output', '')}|executed:offline",
            "llm_backend": "offline",
        }


def _node_verify(state: _LGState) -> _LGState:
    """Verify the execution output for correctness using the LLM."""
    plan = (state.get("plan") or "")[:2000]
    exec_result = (state.get("execution_result") or "")[:4000]
    user_msg = (state.get("message") or "")[:1000]
    backend = _get_backend()
    messages = [
        {
            "role": "system",
            "content": (
                "You are a quality verification assistant. Review the execution results "
                "against the original plan and goal. Provide:\n"
                "1. A verdict: PASS or FAIL\n"
                "2. A brief summary of what was accomplished\n"
                "3. Any issues, gaps, or suggestions for improvement\n"
                "Be concise but thorough."
            ),
        },
        {
            "role": "user",
            "content": (
                f"Original goal: {user_msg}\n\n"
                f"Plan:\n{plan}\n\n"
                f"Execution results:\n{exec_result}\n\n"
                "Verify the results and provide your assessment."
            ),
        },
    ]
    try:
        verify_text = _llm_chat_sync(messages, max_tokens=1536)
        if not verify_text.strip():
            raise ValueError("Empty LLM response")
        return {
            "step": "verified",
            "verification": verify_text,
            "output": f"{state.get('output', '')}|verified",
            "llm_backend": backend,
        }
    except Exception as e:
        logger.exception("LangGraph verify node LLM failed (%s); using offline stub", e)
        return {
            "step": "verified",
            "verification": "[offline] Verification skipped — LLM unavailable.",
            "output": f"{state.get('output', '')}|verified:offline",
            "llm_backend": "offline",
        }


def build_demo_app():
    g = StateGraph(_LGState)
    g.add_node("plan_step", _node_plan)
    g.add_node("exec_step", _node_exec)
    g.add_node("verify_step", _node_verify)
    g.set_entry_point("plan_step")
    g.add_edge("plan_step", "exec_step")
    g.add_edge("exec_step", "verify_step")
    g.add_edge("verify_step", END)
    return g.compile()


def run_langgraph_demo(message: str) -> Dict[str, Any]:
    app = build_demo_app()
    out = app.invoke({"message": message})
    return {
        "runtime": "langgraph",
        "llm_backend": out.get("llm_backend", "unknown"),
        "state": dict(out),
    }
