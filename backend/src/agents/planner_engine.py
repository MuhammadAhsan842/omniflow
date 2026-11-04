"""LLM-generated plan DAG, asyncio.gather wave execution, replan on failure."""

from __future__ import annotations

import asyncio
import contextvars
import logging
from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Any, Awaitable, Callable, Dict, List, Optional, Tuple

from src.agents.domain_runners import run_domain_agent
from src.agents.agent_guardrails import verdict_tier_from_step_results
from src.agents.llm_gateway import (
    complete_with_tool_use_retry_on_parse,
    last_structured_used_offline_stub,
)
from src.agents.schemas import PlanDAG, PlanStep
from src.config import settings

logger = logging.getLogger(__name__)

_DELEGATABLE = frozenset({"visual", "geo", "supplier", "complaint", "report", "verify"})  # exclude insight


# --- Live run event bus (for SSE streaming) ----------------------------------
#
# When an SSE caller installs an emitter into this ContextVar, the orchestrator
# pushes structured events (run.started, step.started, step.completed, etc.) to
# the queue as the DAG executes. asyncio.create_task inherits the context, so
# events from inner steps reach the SSE generator without threading callbacks
# through every signature.
EventEmitter = Callable[[Dict[str, Any]], Awaitable[None]]
_run_event_emitter: contextvars.ContextVar[Optional[EventEmitter]] = contextvars.ContextVar(
    "omniflow_run_event_emitter", default=None
)


def set_run_event_emitter(emitter: Optional[EventEmitter]) -> contextvars.Token:
    """Install an emitter for the current asyncio context. Returns a token for reset."""
    return _run_event_emitter.set(emitter)


def reset_run_event_emitter(token: contextvars.Token) -> None:
    _run_event_emitter.reset(token)


async def _emit(event_type: str, **fields: Any) -> None:
    """Best-effort emit; never raises into the orchestrator path."""
    emitter = _run_event_emitter.get()
    if emitter is None:
        return
    try:
        await emitter(
            {
                "event": event_type,
                "ts": datetime.now(timezone.utc).isoformat(),
                **fields,
            }
        )
    except Exception as e:
        logger.debug("event emitter failed: %s", e)


def _safe_float(v: Any, default: float = 0.0) -> float:
    try:
        return float(v)
    except Exception:
        return default


def _needs_wave_context_replay(step: PlanStep, res: Dict[str, Any]) -> bool:
    """
    Detect steps likely starved of peer-wave context:
    - executor/checker steps returning needs_review/failed
    - scoring/flag metrics that remained 0 in first pass
    """
    if step.tool not in {"executor", "checker"}:
        return False
    if str(res.get("status", "")) in {"needs_review", "failed"}:
        return True
    metrics = res.get("metrics") or {}
    for k in ("accounts_scored", "leads_scored", "cfo_signoff_flags"):
        if _safe_float(metrics.get(k, -1.0), -1.0) == 0.0:
            return True
    return False


def _build_wave_shared_context(
    wave_results: Dict[str, Dict[str, Any]],
    *,
    exclude_step_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Peer-wave context passed back to domain agents on replay.

    Carries the actual CRM rows a peer fetched (capped) — not just a count —
    so a scoring/flagging step can act on the records instead of guessing.
    """
    peers: Dict[str, Any] = {}
    crm_rows_total = 0
    crm_rows_all: List[Dict[str, Any]] = []
    for sid, r in wave_results.items():
        if exclude_step_id and sid == exclude_step_id:
            continue
        crm_rows = r.get("crm_results") if isinstance(r.get("crm_results"), list) else []
        crm_rows_total += len(crm_rows)
        crm_rows_all.extend(crm_rows)
        peers[sid] = {
            "agent": r.get("agent"),
            "status": r.get("status"),
            "risk": _safe_float(r.get("risk"), 0.0),
            "output_preview": str(r.get("output", ""))[:400],
            "metrics": dict(r.get("metrics") or {}),
            "tool_trace": list(r.get("tool_trace") or [])[:8],
            "crm_results_count": len(crm_rows),
        }
    return {
        "peer_count": len(peers),
        "crm_rows_total": crm_rows_total,
        # Actual records (capped) so peers can score / flag them directly.
        "crm_results": crm_rows_all[:60],
        "peers": peers,
    }


def _worst_status(a: str, b: str) -> str:
    order = {"success": 1, "needs_review": 2, "pending_review": 3, "failed": 4}
    return a if order.get(a, 0) >= order.get(b, 0) else b


def merge_parallel_domain_results(
    step_id: str,
    primary_agent: str,
    secondary_agents: List[str],
    results: List[Dict[str, Any]],
) -> Dict[str, Any]:
    """
    Merge asyncio.gather outputs from primary + secondary domain agents into one step dict.
    """
    if not results:
        return {
            "step_id": step_id,
            "agent": primary_agent,
            "task": "",
            "thought": "[delegation] empty",
            "output": "",
            "status": "failed",
            "risk": 1.0,
            "actions": [],
            "metrics": {},
            "tool_trace": [],
        }
    primary = results[0]
    by_agent: Dict[str, Dict[str, Any]] = {primary_agent: primary}
    for i, sa in enumerate(secondary_agents):
        if i + 1 < len(results):
            by_agent[sa] = results[i + 1]

    st = primary.get("status", "success")
    rk = float(primary.get("risk", 0.05))
    for sa in secondary_agents:
        r = by_agent.get(sa) or {}
        st = _worst_status(st, str(r.get("status", "success")))
        rk = max(rk, float(r.get("risk", 0.05)))

    chunks: List[str] = []
    for ag, res in by_agent.items():
        chunks.append(f"## {ag}\n{str(res.get('output', '')).strip()}")
    output = "\n\n".join(chunks)

    thoughts = " | ".join(
        f"{ag}:{(res.get('thought') or '')[:240]}"
        for ag, res in by_agent.items()
    )
    actions: List[str] = []
    seen: set[str] = set()
    for res in by_agent.values():
        for x in res.get("actions") or []:
            if isinstance(x, str) and x not in seen:
                seen.add(x)
                actions.append(x)
    traces: List[str] = []
    for res in by_agent.values():
        traces.extend(res.get("tool_trace") or [])
    tool_trace = list(dict.fromkeys(traces))[:64]

    crm_all: List[Dict[str, Any]] = []
    for res in by_agent.values():
        crm_all.extend(res.get("crm_results") or [])

    out: Dict[str, Any] = {
        "step_id": step_id,
        "agent": primary_agent,
        "task": primary.get("task", ""),
        "thought": thoughts[:8000],
        "output": output[:16000],
        "status": st,
        "risk": rk,
        "actions": actions[:32],
        "metrics": {
            "tool_calls": float(len(tool_trace)),
            "crm_calls": float(len(crm_all)),
            "delegated_agents": float(len(by_agent)),
        },
        "tool_trace": tool_trace,
        "crm_results": crm_all,
        "delegation": {
            ag: {
                "status": res.get("status"),
                "risk": res.get("risk"),
                "output_preview": str(res.get("output", ""))[:400],
            }
            for ag, res in by_agent.items()
        },
        "delegation_memory_outputs": {
            ag: str(res.get("output", ""))[:4000] for ag, res in by_agent.items()
        },
    }
    for k in (
        "journal_lines",
        "proposed_outbound_channels",
        "fairness_notes",
        "side_tasks_completed",
        "monetary_exposure_usd",
    ):
        if primary.get(k) is not None:
            out[k] = primary[k]
    return out


@dataclass(frozen=True)
class PauseInfo:
    """DAG paused at an `interrupt` step until human approval (persisted HITL)."""

    plan: PlanDAG
    goal: str
    interrupt_step_id: str
    step_results: Dict[str, Dict[str, Any]]


_PLANNER_BASE = """You are PureLens's master planner for milk-adulteration inspections.
Emit a small dependency DAG (≤ 12 steps). Each step must have:
- id: unique token (letters/digits/underscore)
- description: actionable
- agent: one of visual|geo|supplier|complaint|report|verify|insight|system
- tool: one of planner|executor|checker|critic|staging|interrupt|commit
- depends_on: list of step ids (empty allowed)

The inspection sequence is FIXED — every milk case runs all six specialist/
synthesis agents, every time, in this shape:
1. One `insight` executor step (no deps) — frame the case from the goal text
   (sample id, supplier, location, any photo reference).
2. Four PARALLEL executor steps, each depending only on step 1, one per
   specialist: agent=visual, agent=geo, agent=supplier, agent=complaint. Do
   NOT combine specialists into one step via `secondary_agents` — each needs
   its own step so its signal count is individually visible in the audit
   trail.
3. One `report` executor step depending on all four specialist steps —
   drafts the dossier. The server computes the real verdict tier from
   specialist signal counts; the Report Writer must use that tier, never
   invent one.
4. One `verify` CHECKER step depending on the report step — adversarial
   review before filing.
5. ALWAYS append `staging` → `system` `interrupt` → `commit` after verify
   (dependency order). The server decides at runtime whether the interrupt
   pauses for a human (HIGH/CRITICAL final signal tier, including cases
   escalated by the Visual Inspector after a photo) or auto-clears for
   LOW/MEDIUM. Do not omit the interrupt steps based on preliminary tags.

Rules:
- Never add CRM, payment, marketing, or HR steps — those systems are out of
  scope for PureLens.
- Do not skip any of the six specialist/synthesis roles, even when the goal
  text is sparse — a missing photo or missing supplier record is itself
  something the relevant specialist must report honestly (e.g. "no photo
  analyzed"), not a reason to omit that step.
- Do not use `secondary_agents` in this pipeline; every step above already
  names exactly the agent it needs.
"""


def get_planner_system_prompt() -> str:
    return _PLANNER_BASE


def topological_levels(step_map: Dict[str, PlanStep]) -> List[List[str]]:
    deps = {sid: set(step_map[sid].depends_on) for sid in step_map}
    for sid, st in step_map.items():
        for d in st.depends_on:
            if d not in step_map:
                raise ValueError(f"Step {sid} depends on unknown id {d}")
    levels: List[List[str]] = []
    remaining = set(step_map.keys())
    done: set[str] = set()
    while remaining:
        ready = sorted(sid for sid in remaining if deps[sid] <= done)
        if not ready:
            raise ValueError("Plan contains a cycle or unsatisfiable dependencies")
        levels.append(ready)
        done.update(ready)
        remaining -= set(ready)
    return levels


async def build_plan_dag(
    goal: str, failure_note: Optional[str] = None
) -> Tuple[PlanDAG, bool]:
    """Returns ``(plan, used_offline_stub)`` so callers can surface ops metadata."""
    note = f"\n\nRe-plan after failure:\n{failure_note}" if failure_note else ""
    user_messages = [{"role": "user", "content": f"Business goal:\n{goal}{note}"}]
    plan = await complete_with_tool_use_retry_on_parse(
        system=get_planner_system_prompt(),
        user_messages=user_messages,
        response_model=PlanDAG,
        tool_name="emit_plan",
        tool_description="Emit the full plan as a validated DAG.",
    )
    return plan, last_structured_used_offline_stub()


_CHECKER_PROMPT_PREFIX = (
    "CHECKER ROLE — you are reviewing prior step outputs already present in your context. "
    "DO NOT re-produce the deliverable. Your job is to surface disagreements and gaps. Output ONLY:\n"
    "  1. Verdict: AGREE | DISAGREE | PARTIAL\n"
    "  2. Specific discrepancies (one short line each; empty list if none)\n"
    "  3. Missing items (one short line each; empty list if none)\n"
    "  4. Confidence: HIGH | MED | LOW with a one-sentence reason\n"
    "Keep total output under ~120 words. No restating prior work.\n"
)

_SYNTHESIZER_PROMPT_PREFIX = (
    "SYNTHESIZER ROLE — multiple prior steps have produced detailed outputs already in your context. "
    "DO NOT re-derive scorecards, tables, or per-item data that prior steps emitted. "
    "Your output is a short executive synthesis ONLY:\n"
    "  1. Top 3 priorities (one line each)\n"
    "  2. Top 3 concrete next actions (with owner / timeline if implied)\n"
    "  3. One-line overall verdict\n"
    "Keep total output under ~180 words. No restating prior data.\n"
)


def _is_synthesizer_executor(
    step: PlanStep, plan: Optional["PlanDAG"]
) -> bool:
    """An executor that depends on a checker step → treat as synthesizer.

    These are the s4-style "now write the executive summary" steps; without
    this hint the LLM tends to re-emit the full prior scorecard.
    """
    if plan is None or not step.depends_on:
        return False
    smap = {s.id: s for s in plan.steps}
    for dep_id in step.depends_on:
        dep = smap.get(dep_id)
        if dep is not None and dep.tool == "checker":
            return True
    return False


def _summarize_plan_for_planner_step(plan: Optional["PlanDAG"]) -> str:
    """Build a real, human-meaningful summary of the DAG the planner produced.

    Replaces the previous hardcoded `"Plan step s1 ready"` no-op output with
    actual structural information about the plan that just got built.
    """
    if plan is None or not plan.steps:
        return "Plan DAG unavailable at planner step (replan or empty plan)."
    steps = plan.steps
    n = len(steps)
    agents_seq = [f"{s.agent}.{s.tool}" for s in steps]
    agents_distinct = sorted({s.agent for s in steps})
    tools_distinct = sorted({s.tool for s in steps})
    hitl_steps = [s.id for s in steps if s.tool == "interrupt"]
    # Wave depth via depends_on (simple topological levels)
    level: Dict[str, int] = {}
    smap = {s.id: s for s in steps}
    for s in steps:
        deps = [d for d in (s.depends_on or []) if d in smap]
        level[s.id] = 0 if not deps else 1 + max(level.get(d, 0) for d in deps)
    max_wave = max(level.values()) + 1 if level else 1
    return (
        f"Planned {n} steps across {len(agents_distinct)} agent role(s) "
        f"({', '.join(agents_distinct)}) using tools: {', '.join(tools_distinct)}. "
        f"Topological depth: {max_wave} wave(s). "
        f"Flow: {' → '.join(agents_seq)}. "
        f"HITL gate(s): {hitl_steps if hitl_steps else 'none'}."
    )


async def execute_plan_step(
    step: PlanStep,
    goal: str,
    step_results: Dict[str, Dict[str, Any]],
    *,
    correlation_id: str,
    thread_id: str,
    tx_stage: Callable[[str, str, Dict[str, Any]], Dict[str, Any]],
    plan: Optional["PlanDAG"] = None,
) -> Dict[str, Any]:
    """Execute a single plan step, wrapping the dispatcher with live SSE events.

    The actual branch logic lives in `_execute_step_branches`; this wrapper
    handles only the event-bus emission so the SSE endpoint can stream
    `step.started` / `step.completed` / `step.failed` as the DAG runs.
    """
    started_at = datetime.now(timezone.utc)
    await _emit(
        "step.started",
        step_id=step.id,
        agent=step.agent,
        tool=step.tool,
        description=(step.description or "")[:300],
        depends_on=list(step.depends_on or []),
        thread_id=thread_id,
        correlation_id=correlation_id,
    )
    try:
        result = await _execute_step_branches(
            step,
            goal,
            step_results,
            correlation_id=correlation_id,
            thread_id=thread_id,
            tx_stage=tx_stage,
            plan=plan,
        )
    except Exception as e:
        await _emit(
            "step.failed",
            step_id=step.id,
            agent=step.agent,
            tool=step.tool,
            error=str(e)[:240],
            thread_id=thread_id,
            duration_ms=int((datetime.now(timezone.utc) - started_at).total_seconds() * 1000),
        )
        raise
    duration_ms = int((datetime.now(timezone.utc) - started_at).total_seconds() * 1000)
    await _emit(
        "step.completed",
        step_id=step.id,
        agent=result.get("agent") or step.agent,
        tool=step.tool,
        status=result.get("status"),
        output_preview=str(result.get("output") or "")[:400],
        risk=result.get("risk"),
        role_hint=(result.get("planner_meta") or {}).get("role_hint")
        if isinstance(result.get("planner_meta"), dict)
        else None,
        thread_id=thread_id,
        duration_ms=duration_ms,
    )
    return result


async def _execute_step_branches(
    step: PlanStep,
    goal: str,
    step_results: Dict[str, Dict[str, Any]],
    *,
    correlation_id: str,
    thread_id: str,
    tx_stage: Callable[[str, str, Dict[str, Any]], Dict[str, Any]],
    plan: Optional["PlanDAG"] = None,
) -> Dict[str, Any]:
    """Pure dispatch — branch on step.tool and return the step result dict."""
    # The replay path (run_plan_dag_continue) passes a merged dict that also
    # carries `_wave_shared_context`. Lift it to the top level of ctx so
    # run_domain_agent finds it where it looks (ctx["_wave_shared_context"]),
    # and keep step_results clean (step-id keys only).
    wave_shared_context = None
    if isinstance(step_results, dict) and "_wave_shared_context" in step_results:
        step_results = dict(step_results)
        wave_shared_context = step_results.pop("_wave_shared_context", None)
    ctx = {"step_results": step_results, "correlation_id": correlation_id, "thread_id": thread_id}
    if wave_shared_context is not None:
        ctx["_wave_shared_context"] = wave_shared_context

    if step.tool == "planner":
        plan_summary = _summarize_plan_for_planner_step(plan)
        n_steps = len(plan.steps) if plan is not None else 0
        return {
            "step_id": step.id,
            "agent": step.agent,
            "task": goal,
            "thought": "[planner] DAG emitted by LLM; summarising structure for the trace",
            "output": plan_summary,
            "status": "success",
            "risk": 0.01,
            "actions": ["dag_emitted"],
            "metrics": {"planned_steps": float(n_steps)},
            "tool_trace": ["planner:dag_emitted"],
        }

    if step.tool == "executor":
        eff_agent = step.agent if step.agent in _DELEGATABLE else "insight"
        secondaries = [a for a in (step.secondary_agents or []) if a in _DELEGATABLE and a != eff_agent]
        synth = _is_synthesizer_executor(step, plan)
        role_prefix = _SYNTHESIZER_PROMPT_PREFIX if synth else ""
        task_primary = f"{role_prefix}{step.description}\n\nOverall goal:\n{goal}"
        if not secondaries:
            res = await run_domain_agent(eff_agent, task_primary, ctx)
            res["step_id"] = step.id
            if synth:
                res.setdefault("planner_meta", {})["role_hint"] = "synthesizer"
            return res
        parts = await asyncio.gather(
            run_domain_agent(eff_agent, task_primary, ctx),
            *[
                run_domain_agent(
                    sa,
                    f"{role_prefix}[Parallel specialist — same plan step] {step.description}\n\nOverall goal:\n{goal}",
                    ctx,
                )
                for sa in secondaries
            ],
        )
        merged = merge_parallel_domain_results(step.id, eff_agent, secondaries, list(parts))
        if synth:
            merged.setdefault("planner_meta", {})["role_hint"] = "synthesizer"
        return merged

    if step.tool == "checker":
        eff_agent = step.agent if step.agent in _DELEGATABLE else "insight"
        secondaries = [a for a in (step.secondary_agents or []) if a in _DELEGATABLE and a != eff_agent]
        chk = (
            f"{_CHECKER_PROMPT_PREFIX}"
            f"Step description being checked: {step.description}\n"
            f"Overall goal: {goal}"
        )
        if not secondaries:
            res = await run_domain_agent(eff_agent, chk, ctx)
            res["step_id"] = step.id
            res.setdefault("planner_meta", {})["role_hint"] = "checker"
            return res
        parts = await asyncio.gather(
            run_domain_agent(eff_agent, chk, ctx),
            *[
                run_domain_agent(
                    sa,
                    f"{_CHECKER_PROMPT_PREFIX}[Parallel check — same plan step] "
                    f"Step description being checked: {step.description}\n"
                    f"Overall goal: {goal}",
                    ctx,
                )
                for sa in secondaries
            ],
        )
        merged = merge_parallel_domain_results(step.id, eff_agent, secondaries, list(parts))
        merged.setdefault("planner_meta", {})["role_hint"] = "checker"
        return merged

    if step.tool == "critic":
        res = await run_domain_agent(
            "insight",
            f"Critic review of prior step outputs for goal: {goal}",
            ctx,
        )
        res["step_id"] = step.id
        return res

    if step.tool == "staging":
        step_ids = list(step_results.keys())
        # Aggregate concrete change signals (CRM rows, monetary exposure, outbound channels)
        # so the staging output line conveys *what* is being staged, not just an opaque UUID.
        crm_rows = 0
        monetary_max = 0.0
        outbound_channels: set[str] = set()
        for r in step_results.values():
            if not isinstance(r, dict):
                continue
            crm = r.get("crm_results")
            if isinstance(crm, list):
                crm_rows += len(crm)
            m = r.get("monetary_exposure_usd")
            try:
                if m is not None and float(m) > monetary_max:
                    monetary_max = float(m)
            except Exception:
                pass
            ch = r.get("proposed_outbound_channels") or []
            if isinstance(ch, list):
                outbound_channels.update(str(c) for c in ch if c)
        payload = {
            "steps": step_ids,
            "summary": {k: v.get("output", "")[:400] for k, v in step_results.items()},
            "crm_rows_touched": crm_rows,
            "monetary_exposure_max_usd": monetary_max,
            "proposed_outbound_channels": sorted(outbound_channels),
        }
        patch = tx_stage(step.agent or "insight", "staging", payload)
        patch_short = (patch.get("patch_id") or "")[:8]
        # Build a human-meaningful output line so the trace says what was staged.
        bits = [f"Staged patch {patch_short}: {len(step_ids)} step(s) [{', '.join(step_ids)}]"]
        if crm_rows:
            bits.append(f"{crm_rows} CRM row(s)")
        if monetary_max > 0:
            bits.append(f"max monetary exposure ${monetary_max:,.0f}")
        if outbound_channels:
            bits.append(f"outbound: {', '.join(sorted(outbound_channels))}")
        return {
            "step_id": step.id,
            "agent": step.agent,
            "task": goal,
            "thought": "[staging] reversible patch staged — see _patch.data for full diff",
            "output": " · ".join(bits),
            "status": "success",
            "risk": 0.02,
            "actions": ["staged_json_patch"],
            "metrics": {
                "staged_steps": float(len(step_ids)),
                "crm_rows_touched": float(crm_rows),
                "monetary_exposure_max_usd": monetary_max,
            },
            "tool_trace": [f"stage:patch={patch_short}:steps={len(step_ids)}:crm_rows={crm_rows}"],
            "_patch": patch,
        }

    if step.tool == "interrupt":
        # Gate on the FINAL computed tier (specialist signals + report stamp),
        # not the preliminary seed tag — so a photo that escalates visual risk
        # to HIGH/CRITICAL still pauses for a human.
        clean_results = {
            k: v
            for k, v in (step_results or {}).items()
            if isinstance(v, dict) and k != "_wave_shared_context"
        }
        tier = verdict_tier_from_step_results(clean_results)
        if tier in ("HIGH", "CRITICAL"):
            return {
                "step_id": step.id,
                "agent": "system",
                "task": goal,
                "thought": f"[interrupt] human gate required — final verdict_tier={tier}",
                "output": f"⏸ Awaiting human review (final tier {tier})",
                "status": "pending_review",
                "risk": 0.85 if tier == "CRITICAL" else 0.75,
                "actions": [],
                "metrics": {},
                "verdict_tier": tier,
                "tool_trace": [f"interrupt:pause:{tier.lower()}"],
            }
        return {
            "step_id": step.id,
            "agent": "system",
            "task": goal,
            "thought": f"[interrupt] auto-cleared — final verdict_tier={tier} (no human gate)",
            "output": f"Human gate skipped — final tier {tier} does not require approval",
            "status": "success",
            "risk": 0.05,
            "actions": ["hitl_auto_clear"],
            "metrics": {},
            "verdict_tier": tier,
            "tool_trace": [f"interrupt:auto_clear:{tier.lower()}"],
        }

    if step.tool == "commit":
        return {
            "step_id": step.id,
            "agent": step.agent,
            "task": goal,
            "thought": "[commit] marker",
            "output": "Commit step executed (orchestrator finalises patches)",
            "status": "success",
            "risk": 0.0,
            "actions": [],
            "metrics": {},
            "tool_trace": [],
        }

    return {
        "step_id": step.id,
        "agent": step.agent,
        "task": goal,
        "thought": "[unknown_tool]",
        "output": f"Unhandled tool {step.tool}",
        "status": "failed",
        "risk": 0.1,
        "actions": [],
        "metrics": {},
        "tool_trace": [],
    }


async def run_plan_dag_continue(
    plan: PlanDAG,
    goal: str,
    step_results: Dict[str, Dict[str, Any]],
    *,
    correlation_id: str,
    thread_id: str,
    tx_stage: Callable[[str, str, Dict[str, Any]], Dict[str, Any]],
    hitl_pause: bool = True,
) -> Tuple[Dict[str, Dict[str, Any]], Optional[PauseInfo]]:
    """
    Execute topological levels; skip steps already present in `step_results`.
    When `hitl_pause` and a step uses tool `interrupt` with `pending_review`, return early with `PauseInfo`.
    """
    smap = plan.step_by_id()
    levels = topological_levels(smap)
    step_results = dict(step_results)
    total_waves = len(levels)

    for wave_idx, level in enumerate(levels):
        to_run = [sid for sid in level if sid not in step_results]
        if not to_run:
            continue
        await _emit(
            "wave.started",
            wave_index=wave_idx,
            wave_total=total_waves,
            step_ids=list(to_run),
            thread_id=thread_id,
            correlation_id=correlation_id,
        )

        async def _run(sid: str) -> Tuple[str, Dict[str, Any]]:
            st = smap[sid]
            r = await execute_plan_step(
                st,
                goal,
                step_results,
                correlation_id=correlation_id,
                thread_id=thread_id,
                tx_stage=tx_stage,
                plan=plan,
            )
            return sid, r

        pairs: List[Tuple[str, Dict[str, Any]]] = list(
            await asyncio.gather(*[_run(sid) for sid in to_run])
        )
        wave_results: Dict[str, Dict[str, Any]] = {sid: res for sid, res in pairs}

        # Replay likely context-starved executor/checker steps once using same-wave outputs.
        # This preserves first-pass parallelism while allowing peers to consume CRM outputs.
        peer_has_crm = any(bool((r.get("crm_results") or [])) for r in wave_results.values())
        replay_ids = [
            sid for sid in to_run if _needs_wave_context_replay(smap[sid], wave_results.get(sid, {}))
        ]
        if peer_has_crm and replay_ids:
            async def _replay(sid: str) -> Tuple[str, Dict[str, Any]]:
                st = smap[sid]
                replay_ctx = {
                    **step_results,
                    **wave_results,
                    "_wave_shared_context": _build_wave_shared_context(
                        wave_results, exclude_step_id=sid
                    ),
                }
                r = await execute_plan_step(
                    st,
                    goal,
                    replay_ctx,
                    correlation_id=correlation_id,
                    thread_id=thread_id,
                    tx_stage=tx_stage,
                    plan=plan,
                )
                r.setdefault("planner_meta", {})
                if isinstance(r["planner_meta"], dict):
                    r["planner_meta"]["wave_context_replay"] = True
                    r["planner_meta"]["wave_context_replay_reason"] = "peer_wave_crm_or_zero_metrics"
                return sid, r

            replay_pairs = await asyncio.gather(*[_replay(sid) for sid in replay_ids])
            for sid, replay_res in replay_pairs:
                wave_results[sid] = replay_res

        for sid in to_run:
            res = wave_results[sid]
            step_results[sid] = res
            if res.get("status") == "failed":
                raise RuntimeError(f"Step {sid} failed: {res.get('output')}")

        await _emit(
            "wave.completed",
            wave_index=wave_idx,
            wave_total=total_waves,
            step_ids=list(to_run),
            statuses={sid: wave_results[sid].get("status") for sid in to_run},
            thread_id=thread_id,
        )

        if hitl_pause:
            for sid in to_run:
                st = smap[sid]
                if (
                    st.tool == "interrupt"
                    and step_results[sid].get("status") == "pending_review"
                ):
                    await _emit(
                        "interrupt.fired",
                        step_id=sid,
                        thread_id=thread_id,
                        correlation_id=correlation_id,
                    )
                    return step_results, PauseInfo(
                        plan=plan,
                        goal=goal,
                        interrupt_step_id=sid,
                        step_results=step_results,
                    )

    return step_results, None


async def run_plan_dag(
    plan: PlanDAG,
    goal: str,
    *,
    correlation_id: str,
    thread_id: str,
    tx_stage: Callable[[str, str, Dict[str, Any]], Dict[str, Any]],
    hitl_pause: bool = True,
) -> Tuple[Dict[str, Dict[str, Any]], Optional[PauseInfo]]:
    """Run full DAG from empty results (alias for `run_plan_dag_continue`)."""
    return await run_plan_dag_continue(
        plan,
        goal,
        {},
        correlation_id=correlation_id,
        thread_id=thread_id,
        tx_stage=tx_stage,
        hitl_pause=hitl_pause,
    )


async def run_plan_with_replan(
    goal: str,
    *,
    correlation_id: str,
    thread_id: str,
    tx_stage: Callable[[str, str, Dict[str, Any]], Dict[str, Any]],
    max_passes: Optional[int] = None,
    allow_hitl_pause: bool = True,
) -> Tuple[PlanDAG, Dict[str, Dict[str, Any]], Optional[PauseInfo], bool]:
    """
    Orchestration loop: **Goal → PlanDAG** (LLM `emit_plan`) → **parallel waves**
    (`run_plan_dag_continue` / `asyncio.gather` per topological level) → optional **HITL pause**
    at `interrupt` steps → on any step failure, **replan** (up to `max_passes` attempts).

    The trailing bool is **plan_used_offline_stub**: True if the plan DAG came from the deterministic
    offline stub (no working LLM path), so UIs and operators can show remediation instead of guessing.
    """
    passes = max_passes if max_passes is not None else settings.OMNI_PLAN_MAX_PASSES
    hitl_pause = settings.OMNI_HITL_PAUSE_ENABLED and allow_hitl_pause
    failure_note: Optional[str] = None
    last_plan: Optional[PlanDAG] = None
    for _attempt in range(passes):
        if failure_note is not None:
            await _emit(
                "plan.replanning",
                attempt=_attempt + 1,
                reason=str(failure_note)[:240],
                thread_id=thread_id,
                correlation_id=correlation_id,
            )
        plan, used_stub = await build_plan_dag(goal, failure_note=failure_note)
        last_plan = plan
        await _emit(
            "plan.built",
            attempt=_attempt + 1,
            n_steps=len(plan.steps),
            agents=sorted({s.agent for s in plan.steps}),
            tools=sorted({s.tool for s in plan.steps}),
            used_offline_stub=used_stub,
            thread_id=thread_id,
            correlation_id=correlation_id,
        )
        try:
            results, pause = await run_plan_dag(
                plan,
                goal,
                correlation_id=correlation_id,
                thread_id=thread_id,
                tx_stage=tx_stage,
                hitl_pause=hitl_pause,
            )
            return plan, results, pause, used_stub
        except Exception as e:
            failure_note = str(e)
            logger.warning("plan pass failed, replanning: %s", failure_note)
    assert last_plan is not None
    raise RuntimeError(failure_note or "exhausted plan retries")
