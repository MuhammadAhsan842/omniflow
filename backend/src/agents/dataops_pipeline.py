"""Plan → safe Python eval on sample data → LLM self-verify (DataOps tutorial pattern)."""

from __future__ import annotations

import json
import logging
from typing import Any, Dict

from simpleeval import SimpleEval

from src.agents.llm_gateway import chat_completion, get_resolved_llm_backend

logger = logging.getLogger(__name__)

_SAFE_FUNCS: Dict[str, Any] = {
    "sum": sum,
    "min": min,
    "max": max,
    "len": len,
    "sorted": sorted,
    "abs": abs,
    "round": round,
    "all": all,
    "any": any,
}


async def run_dataops_self_verify(
    *,
    plan_text: str,
    python_expr: str,
    sample_data: Dict[str, Any],
    expectation_hint: str | None = None,
) -> Dict[str, Any]:
    """
    1) Execute `python_expr` with names bound to `sample_data` keys + `data` = sample_data.
    2) Ask LLM (or offline stub) whether the result satisfies the plan + hint.
    """
    expr = (python_expr or "").strip()
    if len(expr) > 8000:
        return {"ok": False, "error": "python_expr too long"}

    eval_names = {"data": sample_data}
    for k, v in (sample_data or {}).items():
        if isinstance(k, str) and k and not k.startswith("_"):
            eval_names[k] = v
    try:
        ev = SimpleEval(names=eval_names, functions=_SAFE_FUNCS)
        exec_result = ev.eval(expr)
    except Exception as e:
        return {
            "ok": False,
            "phase": "execute",
            "error": str(e),
            "plan": plan_text,
        }

    backend = get_resolved_llm_backend()
    verify_prompt = (
        "You are a DataOps verifier. Given a plan, Python expression result, and optional hint, "
        "reply with JSON only: {\"pass\": true|false, \"reason\": \"...\"}.\n\n"
        f"PLAN:\n{plan_text}\n\n"
        f"RESULT_JSON:\n{json.dumps(exec_result, default=str)[:12000]}\n\n"
        f"HINT:\n{expectation_hint or '(none)'}\n"
    )

    if backend == "offline":
        passed = exec_result is not None and exec_result != [] and exec_result != {}
        return {
            "ok": True,
            "phase": "verify",
            "llm_backend": backend,
            "execute_result": exec_result,
            "verification": {
                "pass": passed,
                "reason": "Offline stub: non-empty result treated as pass.",
            },
        }

    try:
        text = (
            await chat_completion(
                messages=[
                    {"role": "system", "content": "Output valid JSON only."},
                    {"role": "user", "content": verify_prompt},
                ],
                max_tokens=500,
            )
            or ""
        ).strip()
        verdict = json.loads(text[text.find("{") : text.rfind("}") + 1])
        passed = bool(verdict.get("pass"))
        return {
            "ok": True,
            "phase": "verify",
            "llm_backend": backend,
            "execute_result": exec_result,
            "verification": {"pass": passed, "reason": verdict.get("reason", "")},
        }
    except Exception as e:
        logger.debug("dataops verify LLM: %s", e)
        return {
            "ok": True,
            "phase": "verify",
            "llm_backend": backend,
            "execute_result": exec_result,
            "verification": {
                "pass": False,
                "reason": f"Verifier parse/LLM error: {e}",
            },
        }
