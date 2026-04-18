"""AI-assisted workflow drafting, summarization (NL data queries live under agents + omni copilot routes)."""

from __future__ import annotations

import logging
from typing import Any, Dict, List

from src.agents.llm_gateway import chat_completion, extract_json_dict, get_resolved_llm_backend

logger = logging.getLogger(__name__)

DEFAULT_STUB_GRAPH: Dict[str, Any] = {
    "entry": "plan",
    "nodes": {
        "plan": {"type": "task", "name": "frame_goal", "next": "gate"},
        "gate": {
            "type": "branch",
            "condition": "state.get('needs_approval', True)",
            "then": "approve_path",
            "else_": "auto",
        },
        "approve_path": {"type": "task", "name": "human_review", "next": "done"},
        "auto": {"type": "parallel", "nodes": ["sync_a", "sync_b"], "next": "done"},
        "sync_a": {"type": "task", "name": "crm_sync", "next": None},
        "sync_b": {"type": "task", "name": "finance_sync", "next": None},
        "done": {"type": "end"},
    },
}


async def draft_workflow_from_description(description: str) -> Dict[str, Any]:
    """Return a validated graph dict; uses LLM when OPENAI/Ollama available, else stub."""
    system = (
        "You output ONLY valid JSON for OmniFlow control-flow workflows. "
        "Schema: {\"entry\": string, \"nodes\": { id: { \"type\": one of "
        "task|branch|parallel|while_loop|foreach|wait_event|retry|sla|code|end, ... } } }. "
        "Use branch with condition as Python expression on `state`, e.g. state.get('x')==1. "
        "parallel uses key \"nodes\": [start_ids]. code uses language python_expr and source."
    )
    user = f"Describe this business process as a workflow graph:\n{description[:12000]}"
    try:
        if get_resolved_llm_backend() == "offline":
            raise RuntimeError("offline")
        text = await chat_completion(
            [{"role": "system", "content": system}, {"role": "user", "content": user}],
            max_tokens=4096,
        )
        obj = extract_json_dict(text or "")
        if obj and "entry" in obj and "nodes" in obj:
            return obj
    except Exception as e:
        logger.info("draft_workflow LLM path skipped: %s", e)
    return dict(DEFAULT_STUB_GRAPH)


async def summarize_text(subject: str, raw: str) -> List[str]:
    """Three bullet summary."""
    prompt = (
        f"Summarize in exactly 3 short bullet points for subject: {subject}\n\n{raw[:12000]}"
    )
    try:
        if get_resolved_llm_backend() != "offline":
            text = await chat_completion(
                [{"role": "user", "content": prompt}], max_tokens=512
            )
            lines = [ln.strip("- •\t ") for ln in (text or "").splitlines() if ln.strip()]
            return lines[:3] if lines else _fallback_bullets(raw)
    except Exception as e:
        logger.debug("summarize: %s", e)
    return _fallback_bullets(raw)


def _fallback_bullets(raw: str) -> List[str]:
    snippet = raw[:240].replace("\n", " ")
    return [
        "Summary unavailable (LLM offline); content captured.",
        snippet[:120] + ("…" if len(snippet) > 120 else ""),
        "Re-run with OPENAI_API_KEY or Ollama for AI bullets.",
    ]


async def meeting_notes_to_actions(text: str) -> List[Dict[str, Any]]:
    """Extract action items; LLM or heuristic."""
    system = (
        "Extract action items as JSON array of objects with keys: title, owner_guess, due_guess. "
        "Output ONLY JSON."
    )
    try:
        if get_resolved_llm_backend() != "offline":
            out = await chat_completion(
                [{"role": "system", "content": system}, {"role": "user", "content": text[:32000]}],
                max_tokens=2048,
            )
            obj = extract_json_dict(out or "")
            if isinstance(obj, list):
                return obj[:50]
            if isinstance(obj, dict) and "actions" in obj:
                return list(obj["actions"])[:50]
    except Exception as e:
        logger.debug("meeting_notes: %s", e)
    return [{"title": "Review pasted notes and assign owners manually", "owner_guess": None, "due_guess": None}]
