"""LLM-generated plan DAG, asyncio.gather wave execution, replan on failure."""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from src.agents.crm.registry import attachment_block_for_master_agent
from src.agents.domain_runners import run_domain_agent
from src.agents.llm_gateway import (
    complete_with_tool_use_retry_on_parse,
    last_structured_used_offline_stub,
)
from src.agents.schemas import PlanDAG, PlanStep
from src.config import settings

logger = logging.getLogger(__name__)

_DELEGATABLE = frozenset({"talent", "finance", "growth", "market", "insight"})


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
    Compact peer-wave context passed back to domain agents on replay.
    Keeps payload small while preserving CRM evidence + key metrics.
    """
    peers: Dict[str, Any] = {}
    crm_rows_total = 0
    for sid, r in wave_results.items():
        if exclude_step_id and sid == exclude_step_id:
            continue
        crm_rows = r.get("crm_results") if isinstance(r.get("crm_results"), list) else []
        crm_rows_total += len(crm_rows)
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


_PLANNER_BASE = """You are OmniFlow's master hierarchical planner (dynamic CRM-aware).
Emit a small dependency DAG (≤ 12 steps). Each step must have:
- id: unique token (letters/digits/underscore)
- description: actionable
- agent: one of talent|finance|growth|market|insight|system
- tool: one of planner|executor|checker|critic|staging|interrupt|commit
- depends_on: list of step ids (empty allowed)

Rules:
- Start with an insight/planner step with no deps to frame the goal against attached systems.
- When CRM / leads / pipeline work is involved, assign growth executor steps and name the CRM provider (salesforce|hubspot|rest|twenty). For Twenty: `search_contacts` lists people; `query` is for companies/opportunities; person create_lead must include firstName/lastName or email (or a human full name, not a legal entity like “Acme Inc”).
- Use executor for primary domain work; add a parallel checker step when qualification + risk checks should run alongside CRM work.
- **Multi-agent delegation:** when one step needs several domains at once (e.g. growth + finance + legal insight), set `secondary_agents` to the extra domain names (talent|finance|growth|market|insight) on that executor or checker step — they run in parallel and merge. Prefer distinct deps over cramming unrelated work into one agent.
- Finance: any irreversible payment, batch payout, or GL post must flow staging → system interrupt → commit; prefer a critic step to review journal balance narrative before interrupt.
- Market: any email blast, Slack announcement, ads go-live, or Mailchimp send MUST include a system interrupt before commit (human approves copy + audience).
- Talent: high-impact HR (offer, termination, comp) should include interrupt before commit.
- Use system + interrupt for mandatory human gates on sensitive launches.
- End with staging then interrupt then commit when changes are irreversible.
"""


def get_planner_system_prompt() -> str:
    return _PLANNER_BASE + "\n" + attachment_block_for_master_agent()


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


async def execute_plan_step(
    step: PlanStep,
    goal: str,
    step_results: Dict[str, Dict[str, Any]],
    *,
    correlation_id: str,
    thread_id: str,
    tx_stage: Callable[[str, str, Dict[str, Any]], Dict[str, Any]],
) -> Dict[str, Any]:
    ctx = {"step_results": step_results, "correlation_id": correlation_id, "thread_id": thread_id}

    if step.tool == "planner":
        return {
            "step_id": step.id,
            "agent": step.agent,
            "task": goal,
            "thought": "[planner] acknowledged",
            "output": f"Plan step {step.id} ready",
            "status": "success",
            "risk": 0.01,
            "actions": [],
            "metrics": {},
            "tool_trace": [],
        }

    if step.tool == "executor":
        eff_agent = step.agent if step.agent in _DELEGATABLE else "insight"
        secondaries = [a for a in (step.secondary_agents or []) if a in _DELEGATABLE and a != eff_agent]
        task_primary = f"{step.description}\n\nOverall goal:\n{goal}"
        if not secondaries:
            res = await run_domain_agent(eff_agent, task_primary, ctx)
            res["step_id"] = step.id
            return res
        parts = await asyncio.gather(
            run_domain_agent(eff_agent, task_primary, ctx),
            *[
                run_domain_agent(
                    sa,
                    f"[Parallel specialist — same plan step] {step.description}\n\nOverall goal:\n{goal}",
                    ctx,
                )
                for sa in secondaries
            ],
        )
        merged = merge_parallel_domain_results(step.id, eff_agent, secondaries, list(parts))
        return merged

    if step.tool == "checker":
        eff_agent = step.agent if step.agent in _DELEGATABLE else "insight"
        secondaries = [a for a in (step.secondary_agents or []) if a in _DELEGATABLE and a != eff_agent]
        chk = f"Parallel integrity / qualification check for: {goal}"
        if not secondaries:
            res = await run_domain_agent(eff_agent, chk, ctx)
            res["step_id"] = step.id
            return res
        parts = await asyncio.gather(
            run_domain_agent(eff_agent, chk, ctx),
            *[
                run_domain_agent(
                    sa,
                    f"[Parallel check — same plan step] {step.description}\n\n{chk}",
                    ctx,
                )
                for sa in secondaries
            ],
        )
        merged = merge_parallel_domain_results(step.id, eff_agent, secondaries, list(parts))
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
        payload = {
            "steps": list(step_results.keys()),
            "summary": {k: v.get("output", "")[:400] for k, v in step_results.items()},
        }
        patch = tx_stage(step.agent or "insight", "staging", payload)
        return {
            "step_id": step.id,
            "agent": step.agent,
            "task": goal,
            "thought": "[staging] reversible patch staged",
            "output": f"Staged patch {patch.get('patch_id', '')[:8]}",
            "status": "success",
            "risk": 0.02,
            "actions": ["staged_json_patch"],
            "metrics": {},
            "tool_trace": [],
            "_patch": patch,
        }

    if step.tool == "interrupt":
        return {
            "step_id": step.id,
            "agent": "system",
            "task": goal,
            "thought": "[interrupt] human gate",
            "output": "⏸ Awaiting human review (simulated approve in orchestrator)",
            "status": "pending_review",
            "risk": 0.07,
            "actions": [],
            "metrics": {},
            "tool_trace": [],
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

    for level in levels:
        to_run = [sid for sid in level if sid not in step_results]
        if not to_run:
            continue

        async def _run(sid: str) -> Tuple[str, Dict[str, Any]]:
            st = smap[sid]
            r = await execute_plan_step(
                st,
                goal,
                step_results,
                correlation_id=correlation_id,
                thread_id=thread_id,
                tx_stage=tx_stage,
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

        if hitl_pause:
            for sid in to_run:
                st = smap[sid]
                if (
                    st.tool == "interrupt"
                    and step_results[sid].get("status") == "pending_review"
                ):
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
        plan, used_stub = await build_plan_dag(goal, failure_note=failure_note)
        last_plan = plan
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
