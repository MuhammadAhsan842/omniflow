"""PureLens specialist agents: structured tool-use -> Pydantic + semantic memory."""

from __future__ import annotations

import re

import asyncio
import json
import logging
from typing import Any, Dict, List, Literal, Optional

from src.agents.agent_guardrails import apply_domain_guardrails
from src.agents.context import run_context_get
from src.agents.crm.gateway import dispatch
from src.agents.embeddings import embed_summary
from src.agents.integrations import execute_domain_tools
from src.agents.web_search import run_duckduckgo_searches
from src.agents.llm_gateway import (
    complete_vision_with_tool_use_retry_on_parse,
    complete_with_tool_use_retry_on_parse,
    last_structured_used_offline_stub,
    vision_capable_backend,
)
from src.agents.persistence import retrieve_recent_thread_memory, retrieve_similar_summaries
from src.agents.schemas import DomainAgentStructuredResponse, DomainAgentWebSynthesisResponse
from src.agents.vision_context import get_pending_image
from src.config import settings

logger = logging.getLogger(__name__)

_VISUAL_GUIDE = """You are the Visual Inspector — assesses a milk sample photo for adulteration cues (colour, separation, foam/froth, visible sediment, container condition).
Honesty (mandatory):
- If no photo was provided for this case, say so plainly in `output` ("No photo analyzed for this sample") and set `metrics['signal_count'] = 0`; never guess or invent a visual finding.
- When a photo is analyzed, describe only what is visible. You are giving a visual judgment call, not a chemical or lab-confirmed test — never claim a substance is "confirmed" or "validated".
- Populate `metrics['signal_count']` with the number of distinct visual red flags you can point to (0 if none / no photo).
- Set `risk` higher when multiple visual cues co-occur (e.g. bluish tint + thin consistency + visible separation).
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_GEO_GUIDE = """You are the Geo-Risk Analyst — rule-based: compares this sample's collection location against seeded high-risk zones/corridors.
Honesty (mandatory):
- Work only from the location and risk-zone data given in the task/context; never invent geography you were not given.
- State plainly that this is a rules match against a seeded list, not live GPS tracking or satellite imagery.
- Populate `metrics['signal_count']` with the number of matched risk factors (0 if the location is not flagged).
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_SUPPLIER_GUIDE = """You are the Supplier Profiler — rule-based: scores this supplier's prior-violation history and documentation completeness.
Honesty (mandatory):
- Work only from the supplier record given in context (prior violations, licence/doc status); never invent history.
- Populate `metrics['signal_count']` with the number of concrete concerns found (repeat violations, missing docs, lapsed licence).
- State clearly this is a documentation/history check, not an on-site audit.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_COMPLAINT_GUIDE = """You are the Complaint Analyst — clusters seeded consumer complaints (WhatsApp/SMS reports) near this supplier/location by time and proximity.
Honesty (mandatory):
- Work only from the complaint records given in context; never fabricate complaints that were not seeded.
- Populate `metrics['signal_count']` with the number of complaints that plausibly cluster with this case (0 if none nearby/recent).
- Distinguish correlation from proof: clustering complaints is a signal, not confirmation of adulteration.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_REPORT_GUIDE = """You are the Report Writer — drafts a concise PUFA-style inspection dossier from the Coordinator's framing and the four specialists' findings.
Honesty (mandatory):
- Do not re-run analysis; synthesize what prior steps already found (visual, geo, supplier, complaint signals) — the server computes the real verdict tier from their signal counts, you must not invent your own.
- State the verdict tier explicitly and justify it only from the specific signals raised in this run.
- Every claim must trace back to a specific specialist's finding in this run; if a specialist reported no data (e.g. no photo), say so in the dossier rather than omitting it.
- Never use words like "validated", "certified", or cite an accuracy percentage — this is an investigative lead for a human inspector, not a lab certificate.
- Keep the dossier COMPLETE but COMPACT: use short labelled sections (Sample, Signals, Tier, Recommendation). Finish every sentence. Do not trail off mid-word. Target ~400–900 words max.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_VERIFY_GUIDE = """You are the Verification Agent — adversarial reviewer of the draft dossier before filing.
Honesty (mandatory):
- Actively look for reasons the draft verdict could be wrong: contradictions between specialists, one weak signal doing too much work, missing context.
- If the server/report tier is LOW or MEDIUM and specialists reported zero/few signals with no contradictions, confirm the dossier is coherent and set status `success` — do NOT invent a PARTIAL or needs_review status for clean cases.
- For HIGH/CRITICAL only: set status `needs_review` (or `pending_review` if you find a real contradiction) rather than rubber-stamping.
- Do not soften a correctly-raised HIGH/CRITICAL call just to make the case easier to close — your job is scrutiny, not speed.
- Finish every sentence; never cut off mid-word.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_INSIGHT_GUIDE = """You are the Coordinator — meta-orchestrator above the PureLens inspection specialists.
- Frame the case from the goal text: sample id, supplier, location, and any photo reference, so each specialist knows what to check.
- Aggregate risk and findings from other steps via context; you do not personally invent adulteration findings.
- Never claim a verdict is "validated" or lab-confirmed — PureLens agents are LLM judgment plus deterministic rules, not an accredited lab test.
- Where a capability is roadmap-only (e.g. RASFF integration, adulterant spectral libraries), say so plainly rather than implying it ran.
Return structured output only via the tool.
Optional: `web_searches` — up to 5 short DuckDuckGo queries for public facts (server fetches snippets, then runs a second synthesis pass to revise your draft)."""

_SYSTEMS = {
    "visual": _VISUAL_GUIDE,
    "geo": _GEO_GUIDE,
    "supplier": _SUPPLIER_GUIDE,
    "complaint": _COMPLAINT_GUIDE,
    "report": _REPORT_GUIDE,
    "verify": _VERIFY_GUIDE,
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
# role — so a specialist's prompt window contained unrelated peer work and
# started echoing sections that were not its own.
#
# Insight is the meta-orchestrator and legitimately needs to see everything.
# The four independent specialists (visual/geo/supplier/complaint) run in
# parallel off the same Coordinator framing and should NOT see each other's
# draft findings — that would let one specialist's guess bias another's.
# Report and Verify run after all four specialists and must see everything
# to synthesize / adversarially review it.
_AGENT_VISIBLE_ROLES: Dict[str, set[str]] = {
    "insight": {"insight", "visual", "geo", "supplier", "complaint", "report", "verify", "system"},
    "visual": {"visual", "insight", "system"},
    "geo": {"geo", "insight", "system"},
    "supplier": {"supplier", "insight", "system"},
    "complaint": {"complaint", "insight", "system"},
    "report": {"report", "insight", "visual", "geo", "supplier", "complaint", "system"},
    "verify": {"verify", "insight", "visual", "geo", "supplier", "complaint", "report", "system"},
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
    # CRM plumbing kept for engine compatibility but unused by PureLens guides
    # (no agent emits crm_calls) — crm_rows_all will always be empty in practice.
    crm_rows_all: List[Dict[str, Any]] = []
    for _sid, r in filtered.items():
        if isinstance(r.get("crm_results"), list):
            crm_rows_all.extend(r["crm_results"])
    for sid, r in list(filtered.items())[-limit:]:
        # Report/verify need the full specialist/report text — a 220-char cut
        # mid-word made Verify invent PARTIAL / needs_review on clean cases.
        out_limit = 4500 if for_agent in ("report", "verify", "insight") else 500
        raw_out = str(r.get("output", ""))
        if len(raw_out) > out_limit:
            cut = raw_out[:out_limit]
            # Prefer a word boundary so downstream agents never see "trunc—"
            sp = cut.rfind(" ")
            if sp > int(out_limit * 0.6):
                cut = cut[:sp]
            out_disp = cut + " …"
        else:
            out_disp = raw_out
        lines.append(
            f"- {sid}: agent={r.get('agent')} status={r.get('status')} "
            f"signal_count={(r.get('metrics') or {}).get('signal_count', 0)} "
            f"verdict_tier={r.get('verdict_tier')} "
            f"output={out_disp}"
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
    # CRM plumbing kept for engine compatibility but unused by PureLens guides
    # (no agent is instructed to emit crm_calls), so this branch is a no-op
    # in practice — crm_results will always be empty.
    if {"insight"} & visible:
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
    structured: DomainAgentStructuredResponse,
    web_block: str,
    crm_results: List[Dict[str, Any]],
) -> Optional[DomainAgentWebSynthesisResponse]:
    if not web_block.strip():
        return None
    sys = (
        f"{_SYSTEMS[agent]}\n{_SYNTHESIS_SUFFIX}\n"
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
        "verdict_tier",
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


_VISUAL_TOOL_DESCRIPTION = (
    "Structured PureLens agent output: thought, output, status, risk, actions, "
    "metrics (set metrics['signal_count'])."
)


_VISUAL_UNAVAILABLE_OUTPUT = "No photo could be analyzed for this sample due to a technical issue."


async def _visual_fallback_no_vision(
    system: str,
    user_messages: List[Dict[str, Any]],
    *,
    reason: str,
) -> DomainAgentStructuredResponse:
    """Text-only fallback when a photo was provided but vision could not run.

    Never blocks the case, and never silently loses the honesty requirement:
    - If a real (non-offline-stub) text completion succeeds, use it as-is —
      the LLM was told to state the technical issue plainly.
    - If the text path ALSO has no working LLM backend, its generic offline
      stub text ("Offline stub — goal context: ...") does not carry that
      honesty requirement, so we deterministically override the output/
      signal_count rather than surface boilerplate.
    - If the text call raises outright, return a fully deterministic
      response built here. Either way this function never raises.
    """
    note = (
        "\n\n[SYSTEM NOTE] A photo WAS provided for this case, but the vision "
        f"analysis path is unavailable right now ({reason}). You must state in "
        "`output` that no photo could be analyzed due to a technical issue — do "
        "not guess at its contents — and set metrics['signal_count'] = 0."
    )
    fallback_messages = list(user_messages)
    if fallback_messages and fallback_messages[-1].get("role") == "user":
        last = fallback_messages[-1]
        fallback_messages[-1] = {**last, "content": str(last.get("content", "")) + note}
    else:
        fallback_messages.append({"role": "user", "content": note})
    try:
        result = await complete_with_tool_use_retry_on_parse(
            system=system,
            user_messages=fallback_messages,
            response_model=DomainAgentStructuredResponse,
            tool_name="submit_agent_result",
            tool_description=_VISUAL_TOOL_DESCRIPTION,
        )
    except Exception as e:  # pragma: no cover — complete_with_tool_use_retry_on_parse
        # already falls back to an offline stub internally and practically
        # never raises; this is a last-resort net in case that ever changes.
        logger.warning("Visual Inspector text fallback also failed (%s); using deterministic stub.", e)
        return DomainAgentStructuredResponse(
            thought=f"[fallback] vision and text completion both failed: {reason}",
            output=_VISUAL_UNAVAILABLE_OUTPUT,
            status="success",
            risk=0.05,
            metrics={"signal_count": 0.0},
        )
    if last_structured_used_offline_stub():
        logger.info(
            "Visual Inspector: text-only fallback also had no working LLM backend; "
            "overriding offline-stub boilerplate with the honest no-photo note."
        )
        return result.model_copy(
            update={
                "output": _VISUAL_UNAVAILABLE_OUTPUT,
                "status": "success",
                "metrics": {**(result.metrics or {}), "signal_count": 0.0},
                "thought": (result.thought or "")
                + f"\n[fallback] offline stub used for text-only fallback too; vision reason: {reason}",
            }
        )
    return result


async def _run_visual_inspector(
    system: str, user_messages: List[Dict[str, Any]]
) -> DomainAgentStructuredResponse:
    """Visual Inspector entry point: real vision when a photo + OpenAI-compatible
    backend are both available, else an honest graceful fallback that never
    blocks the case (see PURELENS_BUILD.md Phase 2 notes)."""
    image_data_url = get_pending_image()
    if not image_data_url:
        # No photo submitted for this case — ordinary text-only run; the guide
        # itself instructs the agent to say so honestly.
        structured = await complete_with_tool_use_retry_on_parse(
            system=system,
            user_messages=user_messages,
            response_model=DomainAgentStructuredResponse,
            tool_name="submit_agent_result",
            tool_description=_VISUAL_TOOL_DESCRIPTION,
        )
        return structured.model_copy(
            update={
                "tool_trace": list(structured.tool_trace or []) + ["vision:skipped:no_image"],
            }
        )
    if not vision_capable_backend():
        logger.info(
            "Visual Inspector: photo provided but resolved backend has no vision path; "
            "falling back to text-only."
        )
        structured = await _visual_fallback_no_vision(
            system, user_messages, reason="no vision-capable backend configured"
        )
        return structured.model_copy(
            update={
                "tool_trace": list(structured.tool_trace or []) + ["vision:unavailable:no_backend"],
            }
        )
    try:
        logger.info("Visual Inspector: calling OpenAI multimodal vision path (%s chars)", len(image_data_url))
        structured = await complete_vision_with_tool_use_retry_on_parse(
            system=system,
            user_messages=user_messages,
            image_data_url=image_data_url,
            response_model=DomainAgentStructuredResponse,
            tool_name="submit_agent_result",
            tool_description=_VISUAL_TOOL_DESCRIPTION,
        )
        return structured.model_copy(
            update={
                "tool_trace": list(structured.tool_trace or []) + ["vision:openai_multimodal:ok"],
            }
        )
    except Exception as e:
        logger.warning("Visual Inspector vision call failed (%s); falling back to text-only.", e)
        structured = await _visual_fallback_no_vision(system, user_messages, reason=str(e)[:200])
        return structured.model_copy(
            update={
                "tool_trace": list(structured.tool_trace or [])
                + [f"vision:failed:{str(e)[:80]}"],
            }
        )



_PURELENS_SEED_RE = re.compile(
    r"PURELENS_SEED_SIGNALS:(?:.*?\b)?(?P<agent>geo|supplier|complaint)=(?P<n>\d+(?:\.\d+)?)",
    re.IGNORECASE,
)


def _apply_purelens_seed_signals(agent: str, task: str, structured: DomainAgentStructuredResponse) -> DomainAgentStructuredResponse:
    """Demo override: PURELENS_SEED_SIGNALS:geo=N,supplier=N,complaint=N sets metrics.signal_count."""
    if agent not in ("geo", "supplier", "complaint"):
        return structured
    # Prefer agent-specific match anywhere in a full marker string
    full = re.search(
        r"PURELENS_SEED_SIGNALS:([\w.=,]+)",
        task or "",
        re.IGNORECASE,
    )
    if not full:
        return structured
    blob = full.group(1)
    m = re.search(rf"\b{re.escape(agent)}=(?P<n>\d+(?:\.\d+)?)", blob, re.IGNORECASE)
    if not m:
        return structured
    n = float(m.group("n"))
    metrics = dict(structured.metrics or {})
    metrics["signal_count"] = n
    return structured.model_copy(update={"metrics": metrics})


async def run_domain_agent(agent: str, task: str, ctx: Dict[str, Any]) -> Dict[str, Any]:
    if agent not in _SYSTEMS:
        agent = "insight"
    system = (
        f"{_SYSTEMS[agent]}\n[omni_graph_version={settings.OMNI_GRAPH_VERSION} "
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
                tenant_wide = agent in ("insight", "report", "verify")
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
    if agent == "visual":
        structured = await _run_visual_inspector(system, user_messages)
    else:
        structured = await complete_with_tool_use_retry_on_parse(
            system=system,
            user_messages=user_messages,
            response_model=DomainAgentStructuredResponse,
            tool_name="submit_agent_result",
            tool_description=(
                "Structured PureLens agent output: thought, output, status, risk, actions, "
                "metrics (set metrics['signal_count'] on geo/supplier/complaint steps), "
                "optional web_searches. verdict_tier is set by the server's guardrail layer on "
                "report/verify steps only — do not set it yourself."
            ),
        )
    structured = _apply_purelens_seed_signals(agent, task, structured)
    structured, guard_traces = apply_domain_guardrails(agent, task, structured, ctx)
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
