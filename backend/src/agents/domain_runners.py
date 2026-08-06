"""Domain agents: Anthropic tool_use → Pydantic + CRM gateway + semantic memory."""

from __future__ import annotations

import asyncio
import json
import logging
from typing import Any, Dict, List, Literal, Optional

from src.agents.agent_guardrails import apply_domain_guardrails
from src.agents.context import run_context_get
from src.agents.crm.gateway import dispatch
from src.agents.crm.registry import attachment_block_for_master_agent
from src.agents.embeddings import embed_summary
from src.agents.integrations import execute_domain_tools
from src.agents.web_search import run_duckduckgo_searches
from src.agents.llm_gateway import complete_with_tool_use_retry_on_parse
from src.agents.persistence import retrieve_recent_thread_memory, retrieve_similar_summaries
from src.agents.schemas import DomainAgentStructuredResponse, DomainAgentWebSynthesisResponse
from src.config import settings

logger = logging.getLogger(__name__)

_TALENT_GUIDE = """You are TalentAgent — autonomous HR operations (recruit → onboard → offboard).
Bias & compliance (mandatory):
- Evaluate job-related skills/competencies only; ignore graduation year and demographic proxies.
- Reject or flag any request to use protected characteristics as selection criteria.
- In `fairness_notes`, briefly state the rubric (e.g. skills matrix, structured interview) and that protected attributes were not used.
- Set `risk` higher when compensation, termination, or visa/sponsorship is involved.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_FINANCE_GUIDE = """You are FinanceAgent — invoices, payments, accruals, P&L commentary.
Self-verification (mandatory when you propose accounting entries):
- Populate `journal_lines` with double-entry lines; debits MUST equal credits (server enforces).
- Set `monetary_exposure_usd` to the largest single payment, transfer, or batch total you recommend.
- Act as your own critic: if unsure, set status `needs_review` and explain in `thought`.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_GROWTH_GUIDE = """You are GrowthAgent — lead qualification, CRM sync, contracts, revenue motion.
Execution:
- You MUST use `crm_calls` when the task touches leads, contacts, opportunities, or pipeline (provider: salesforce|hubspot|rest|noop).
- List parallel work in `side_tasks_completed` (e.g. crm_upsert_lead, credit_policy_check_stub, email_sequence_draft).
- Set `monetary_exposure_usd` when deal size or contract value is discussed.
- Prefer `needs_review` when credit/terms/legal wording is ambiguous.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_MARKET_GUIDE = """You are MarketAgent — campaigns, content, audiences, A/B tests.
Safety:
- Never assume messages are sent: set `proposed_outbound_channels` (email|slack|mailchimp|sms|ads) when a send/launch is implied.
- The platform will force `pending_review` before any real outbound; your job is to produce excellent drafts and targeting logic.
- Set `risk` higher for regulatory-sensitive industries (finance, health claims).
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_INSIGHT_GUIDE = """You are InsightAgent — meta-orchestrator above domain agents.
- Decompose cross-functional goals: name dependencies, surface conflicts (e.g. hiring plan vs budget).
- Use `crm_calls` when pipeline or customer truth is required.
- Aggregate risks from other steps via context; propose config/process improvements in `actions`.
- Do not claim money moved or messages sent; you coordinate and recommend.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_SYSTEMS = {
    "talent": _TALENT_GUIDE,
    "finance": _FINANCE_GUIDE,
    "growth": _GROWTH_GUIDE,
    "market": _MARKET_GUIDE,
    "insight": _INSIGHT_GUIDE,
}

_Status = Literal["success", "needs_review", "pending_review", "failed"]

_SYNTHESIS_SUFFIX = """
SECOND PASS — Web-assisted synthesis only (structured tool: submit_web_synthesis).
You receive the task, your draft answer, CRM results already executed on the server, and DuckDuckGo snippets.
Produce a final answer that incorporates snippet facts where they are accurate and relevant; flag conflicts or uncertainty.
Do not request new web searches or CRM operations — this pass is synthesis only."""


def _merge_worst_status(a: _Status, b: _Status) -> _Status:
    order = {"success": 1, "needs_review": 2, "pending_review": 3, "failed": 4}
    return a if order[a] >= order[b] else b


def _append_web_snippets_to_output(draft: str, web_block: str, max_total: int = 16000) -> str:
    sep = "\n\n--- Web (DuckDuckGo) ---\n"
    combined = draft + sep + web_block
    if len(combined) <= max_total:
        return combined
    room = max(0, max_total - len(draft) - len(sep) - 24)
    return draft + sep + (web_block[:room] if room > 0 else "") + "\n…(truncated)"


# Per-role context isolation rules.
#
# Before this change, every agent saw EVERY prior step's output regardless of
# role — so the GrowthAgent's prompt window contained Finance/Talent/Market
# work and started emitting "## finance", "## talent" sections of its own.
#
# Insight is the meta-orchestrator and legitimately needs to see everything.
# Domain agents should see ONLY their own-role history + system events +
# Insight's coordinating output, so they stay in their lane.
_AGENT_VISIBLE_ROLES: Dict[str, set[str]] = {
    "insight": {"insight", "growth", "finance", "talent", "market", "system"},
    "growth":  {"growth", "insight", "system"},
    "finance": {"finance", "insight", "system"},
    "talent":  {"talent", "insight", "system"},
    "market":  {"market", "insight", "system"},
}


def _visible_roles_for(agent: str) -> set[str]:
    return _AGENT_VISIBLE_ROLES.get(agent, _AGENT_VISIBLE_ROLES["insight"])


def _build_step_results_brief(
    step_results: Dict[str, Any],
    *,
    for_agent: str = "insight",
    limit: int = 6,
) -> str:
    if not isinstance(step_results, dict) or not step_results:
        return ""
    visible = _visible_roles_for(for_agent)
    # Filter to role-visible steps only (Insight sees everything).
    filtered = {
        sid: r
        for sid, r in step_results.items()
        if isinstance(r, dict) and (r.get("agent") in visible or for_agent == "insight")
    }
    if not filtered:
        return ""
    lines: List[str] = []
    # CRM rows: only included if at least one filtered step contributes them
    # (e.g. growth/insight steps). Avoids leaking unrelated peer data.
    crm_rows_all: List[Dict[str, Any]] = []
    for _sid, r in filtered.items():
        if isinstance(r.get("crm_results"), list):
            crm_rows_all.extend(r["crm_results"])
    for sid, r in list(filtered.items())[-limit:]:
        lines.append(
            f"- {sid}: agent={r.get('agent')} status={r.get('status')} "
            f"crm_results={len(r.get('crm_results') or [])} "
            f"output={str(r.get('output', ''))[:220]}"
        )
    brief = ""
    if lines:
        brief += (
            f"\nRecent step results (filtered for {for_agent}-visible roles "
            f"= {sorted(visible)}):\n" + "\n".join(lines)
        )
    if crm_rows_all:
        crm_json = json.dumps(crm_rows_all[:60], default=str)[:6000]
        brief += (
            "\n--- CRM records already fetched in this run "
            "(score / flag these directly; do not re-query) ---\n" + crm_json
        )
    return brief


def _build_wave_shared_brief(
    wave_ctx: Dict[str, Any],
    *,
    for_agent: str = "insight",
) -> str:
    if not isinstance(wave_ctx, dict) or not wave_ctx:
        return ""
    peers = wave_ctx.get("peers")
    if not isinstance(peers, dict) or not peers:
        return ""
    visible = _visible_roles_for(for_agent)
    filtered_peers = {
        sid: item
        for sid, item in peers.items()
        if isinstance(item, dict) and (item.get("agent") in visible or for_agent == "insight")
    }
    if not filtered_peers:
        return ""
    lines: List[str] = []
    for sid, item in list(filtered_peers.items())[:8]:
        lines.append(
            f"- peer {sid}: agent={item.get('agent')} status={item.get('status')} "
            f"crm_results_count={item.get('crm_results_count')} "
            f"output={str(item.get('output_preview', ''))[:180]}"
        )
    brief = (
        f"\nSame-wave peer context (second pass, filtered for {for_agent}):\n"
        f"peer_count={len(filtered_peers)} of {wave_ctx.get('peer_count')} "
        f"crm_rows_total={wave_ctx.get('crm_rows_total')}\n"
        + "\n".join(lines)
    )
    # CRM rows visible to this agent: only if growth/insight is in its visible
    # set (the roles that legitimately operate on CRM).
    if {"growth", "insight"} & visible:
        crm_rows = wave_ctx.get("crm_results")
        if isinstance(crm_rows, list) and crm_rows:
            crm_json = json.dumps(crm_rows, default=str)[:6000]
            brief += (
                "\n--- Peer CRM records fetched this wave "
                "(score / flag these directly; do not re-query) ---\n" + crm_json
            )
    return brief


async def _synthesize_after_web(
    agent: str,
    task: str,
    ctx_preview: Dict[str, Any],
    memory_block: str,
    crm_extra: str,
    structured: DomainAgentStructuredResponse,
    web_block: str,
    crm_results: List[Dict[str, Any]],
) -> Optional[DomainAgentWebSynthesisResponse]:
    if not web_block.strip():
        return None
    sys = (
        f"{_SYSTEMS[agent]}{crm_extra}\n{_SYNTHESIS_SUFFIX}\n"
        f"[omni_graph_version={settings.OMNI_GRAPH_VERSION} "
        f"tool_schema_v={settings.OMNI_TOOL_SCHEMA_VERSION}]"
    )
    crm_json = json.dumps(crm_results, default=str)[:6000]
    wb = web_block[: settings.DDG_WEB_SYNTHESIS_MAX_SNIPPET_CHARS]
    user_content = (
        f"Task:\n{task}\nPrior context summary keys: {ctx_preview}\n{memory_block}\n\n"
        f"--- Draft output (revise using snippets) ---\n{structured.output}\n\n"
        f"--- Draft thought ---\n{structured.thought}\n\n"
        f"--- CRM results (already executed; do not re-run) ---\n{crm_json}\n\n"
        f"--- DuckDuckGo snippets ---\n{wb}\n\n"
        "Return the final synthesized answer via submit_web_synthesis."
    )
    try:
        return await complete_with_tool_use_retry_on_parse(
            system=sys,
            user_messages=[{"role": "user", "content": user_content}],
            response_model=DomainAgentWebSynthesisResponse,
            tool_name="submit_web_synthesis",
            tool_description="Final user-facing answer after web snippets; no new web or CRM fields.",
            parse_retries=2,
        )
    except Exception as e:
        logger.warning("Web synthesis second pass failed: %s", e)
        return None


def _to_legacy(agent: str, task: str, data: Dict[str, Any]) -> Dict[str, Any]:
    out = {
        "agent": agent,
        "task": task,
        "thought": data["thought"],
        "output": data["output"],
        "status": data["status"],
        "risk": data["risk"],
        "actions": data["actions"],
        "metrics": data["metrics"],
        "tool_trace": data.get("tool_trace") or [],
    }
    if "crm_results" in data:
        out["crm_results"] = data["crm_results"]
    for k in (
        "monetary_exposure_usd",
        "journal_lines",
        "proposed_outbound_channels",
        "fairness_notes",
        "side_tasks_completed",
    ):
        if k in data and data[k] is not None:
            out[k] = data[k]
    return out


async def _run_crm_calls(structured: DomainAgentStructuredResponse) -> List[Dict[str, Any]]:
    results: List[Dict[str, Any]] = []
    for call in structured.crm_calls[:16]:
        r = await dispatch(call.provider, call.operation, dict(call.payload))
        results.append(
            {
                "provider": call.provider,
                "operation": call.operation,
                "result": r,
            }
        )
    return results


async def run_domain_agent(agent: str, task: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    if agent not in _SYSTEMS:
        agent = "insight"
    crm_extra = ""
    if agent in ("growth", "insight"):
        crm_extra = "\n\n" + attachment_block_for_master_agent()
    system = (
        f"{_SYSTEMS[agent]}{crm_extra}\n[omni_graph_version={settings.OMNI_GRAPH_VERSION} "
        f"tool_schema_v={settings.OMNI_TOOL_SCHEMA_VERSION}]"
    )
    ctx_preview = {
        k: (len(v) if isinstance(v, dict) else str(v)[:80]) for k, v in ctx.items()
    }
    step_results_brief = _build_step_results_brief(
        ctx.get("step_results") or {}, for_agent=agent
    )
    wave_shared_brief = _build_wave_shared_brief(
        ctx.get("_wave_shared_context") or {}, for_agent=agent
    )
    memory_block = ""
    run_ctx = run_context_get()
    db = run_ctx.get("db")
    tenant_id = run_ctx.get("tenant_id")
    thread_id = (ctx.get("thread_id") if isinstance(ctx.get("thread_id"), str) else None) or run_ctx.get(
        "correlation_id"
    )
    if db and tenant_id:
        try:
            if thread_id:
                recent = await retrieve_recent_thread_memory(
                    db,
                    tenant_id=tenant_id,
                    thread_id=str(thread_id),
                    limit=8,
                )
                if recent:
                    memory_block += "\nEarlier on this thread (short-term memory):\n- " + "\n- ".join(
                        r[:450] for r in recent
                    )
            qe = await embed_summary(task[:3000])
            if qe:
                tenant_wide = agent in ("insight", "growth")
                mem = await retrieve_similar_summaries(
                    db,
                    tenant_id=tenant_id,
                    agent=agent,
                    query_embedding=qe,
                    top_k=5,
                    tenant_wide=tenant_wide,
                )
                if mem:
                    scope = "organization (cross-domain)" if tenant_wide else "this agent"
                    memory_block += f"\nRelevant prior decisions ({scope}):\n- " + "\n- ".join(
                        m[:500] for m in mem
                    )
        except Exception:
            pass

    user_messages = [
        {
            "role": "user",
            "content": (
                f"Task:\n{task}\nPrior context summary keys: {ctx_preview}"
                f"{step_results_brief}"
                f"{wave_shared_brief}"
                f"{memory_block}"
            ),
        }
    ]
    structured = await complete_with_tool_use_retry_on_parse(
        system=system,
        user_messages=user_messages,
        response_model=DomainAgentStructuredResponse,
        tool_name="submit_agent_result",
        tool_description=(
            "Structured domain output: thought, output, status, risk, actions, metrics, "
            "optional crm_calls, web_searches, journal_lines (finance), monetary_exposure_usd, "
            "proposed_outbound_channels (market), fairness_notes (talent), side_tasks_completed (growth)."
        ),
    )
    structured, guard_traces = apply_domain_guardrails(agent, task, structured)
    crm_task = _run_crm_calls(structured)
    tools_task = execute_domain_tools(agent, task, structured)
    crm_results, traces = await asyncio.gather(crm_task, tools_task)
    traces = list(traces) + list(guard_traces)
    web_block, web_traces = await run_duckduckgo_searches(agent, structured.web_searches or [])
    crm_trace = [
        f"crm:{r['provider']}:{r['operation']}:ok={r['result'].get('ok')}"
        for r in crm_results
        if isinstance(r.get("result"), dict)
    ]
    synth_trace: List[str] = []
    synthesis_ok = False
    if (
        web_block.strip()
        and settings.DDG_WEB_SYNTHESIS_SECOND_PASS
        and settings.DDG_WEB_SEARCH_ENABLED
    ):
        synth = await _synthesize_after_web(
            agent,
            task,
            ctx_preview,
            memory_block,
            crm_extra,
            structured,
            web_block,
            crm_results,
        )
        if synth is not None:
            merged_actions = list(
                dict.fromkeys((structured.actions or []) + (synth.actions or []))
            )[:32]
            structured = structured.model_copy(
                update={
                    "thought": synth.thought,
                    "output": synth.output,
                    "status": _merge_worst_status(structured.status, synth.status),
                    "risk": max(structured.risk, synth.risk),
                    "actions": merged_actions,
                    "web_searches": [],
                }
            )
            synthesis_ok = True
            synth_trace.append("ddg:synthesis_second_pass:ok")
        else:
            synth_trace.append("ddg:synthesis_second_pass:failed")

    merged_trace = list(
        dict.fromkeys(
            (structured.tool_trace or [])
            + crm_trace
            + web_traces
            + synth_trace
            + traces
        )
    )
    data = structured.model_dump()
    if web_block:
        append_raw = (not synthesis_ok) or settings.DDG_APPEND_RAW_SNIPPETS_AFTER_SYNTHESIS
        if append_raw:
            data["output"] = _append_web_snippets_to_output(data["output"], web_block)
    data["tool_trace"] = merged_trace
    data["crm_results"] = crm_results
    legacy = _to_legacy(agent, task, data)
    legacy["metrics"] = {
        **legacy.get("metrics", {}),
        "tool_calls": float(len(merged_trace)),
        "crm_calls": float(len(crm_results)),
    }
    return legacy
