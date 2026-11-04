"""HTTP API: tenant-scoped runs, rate limits, idempotency, async jobs, signed webhooks, metrics."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, AsyncIterator, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from fastapi.responses import StreamingResponse
from pydantic import BaseModel, Field
from sqlalchemy.exc import IntegrityError, SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.deps import require_agents_permission
from src.agents.llm_gateway import get_resolved_llm_backend
from src.agents.capability_matrix import get_product_capability_matrix
from src.agents.crm.registry import attachment_block_for_master_agent, list_provider_ids
from src.agents.dev_stack_bootstrap import get_last_dev_stack_bootstrap
from src.agents.job_queue import enqueue_agent_run, get_job
from src.agents.job_queue import queue_depth, worker_health
from src.agents.ops_alerts import (
    LOCAL_DEV_STACK_HINT,
    build_operational_alerts,
    probe_workflows_table_present,
    redis_host_port_hint,
)
from src.agents.nl_query_engine import execute_nl_query
from src.agents.omniflow import (
    get_audit_trail,
    redact_pii,
    resume_omniflow_async,
    run_omniflow_async,
)
from src.agents.planner_engine import (
    reset_run_event_emitter,
    set_run_event_emitter,
)
from src.agents.persistence import (
    count_pending_human_interrupts,
    list_pending_human_interrupts,
    mark_stale_human_interrupts,
    record_outcome,
    refresh_all_thresholds_empirical_bayes,
)
from src.agents.redis_control import idempotency_get, idempotency_set, rate_limit_allow
from src.agents.schemas import AgentOutcomeWebhook
from src.agents.security_webhook import verify_webhook_signature
from src.agents.vision_context import reset_pending_image, set_pending_image
from src.config import settings
from src.db.session import get_db

router = APIRouter()

_IMAGE_DATA_URL_PREFIXES = ("data:image/",)


def _validate_image_data_url(value: str | None) -> str | None:
    """Accept only inline data:image/...;base64,... URIs (reject remote URLs / SSRF)."""
    if value is None:
        return None
    raw = value.strip()
    if not raw:
        return None
    lower = raw.lower()
    if lower.startswith("http://") or lower.startswith("https://") or lower.startswith("//"):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="image_data_url must be an inline data:image URI, not a remote URL",
        )
    if not any(lower.startswith(p) for p in _IMAGE_DATA_URL_PREFIXES):
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="image_data_url must start with data:image/",
        )
    if ";base64," not in lower:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="image_data_url must be a base64 data URI (data:image/...;base64,...)",
        )
    if len(raw) > 6_000_000:
        raise HTTPException(
            status.HTTP_400_BAD_REQUEST,
            detail="image_data_url exceeds size limit",
        )
    return raw


def _lift_verdict_tier(result: Dict[str, Any]) -> Dict[str, Any]:
    """Copy guardrail verdict_tier from plan/step results onto the API response."""
    if not isinstance(result, dict):
        return result
    if result.get("verdict_tier"):
        return result
    tier = None
    plan_results = result.get("plan_results") or result.get("results") or {}
    if isinstance(plan_results, dict):
        for res in plan_results.values():
            if isinstance(res, dict) and res.get("verdict_tier"):
                tier = res["verdict_tier"]
                # Prefer CRITICAL > HIGH > MEDIUM > LOW if multiple
                if tier == "CRITICAL":
                    break
    if tier:
        result = {**result, "verdict_tier": tier}
    return result


@router.get("/status")
async def agents_status() -> Dict[str, Any]:
    """Runtime flags for the agent stack (no secrets). Safe to call without auth."""
    redis_ok = False
    try:
        from src.workflow.wait_event_bus import redis_ping_ok

        redis_ok = await redis_ping_ok()
    except Exception:
        redis_ok = False
    workflows_table_ok = await probe_workflows_table_present()
    wait_backend = (
        "redis_lpush_brpop"
        if (getattr(settings, "OMNI_WAIT_EVENT_REDIS", True) and redis_ok)
        else "in_memory asyncio (or Redis unavailable)"
    )
    groq_key = (getattr(settings, "GROQ_API_KEY", "") or "").strip()
    anth_key = (getattr(settings, "ANTHROPIC_API_KEY", "") or "").strip()
    resolved = get_resolved_llm_backend()
    jq_depth = queue_depth()
    jq_worker = worker_health(
        stale_after_seconds=int(getattr(settings, "AGENTS_JOB_WORKER_STALE_SECONDS", 120))
    )
    operational_alerts = build_operational_alerts(
        redis_ok=redis_ok,
        resolved_llm_backend=resolved,
        workflows_table_ok=workflows_table_ok,
        job_queue_enabled=bool(settings.AGENTS_JOB_QUEUE_ENABLED),
        job_worker_ok=jq_worker.get("ok") if isinstance(jq_worker, dict) else None,
    )
    return {
        "status_payload_version": 2,
        "agents_auth_disabled": settings.AGENTS_AUTH_DISABLED,
        "llm_mode": settings.LLM_MODE,
        "resolved_llm_backend": resolved,
        "openai_base_url": settings.OPENAI_BASE_URL,
        "openai_chat_model": settings.OPENAI_CHAT_MODEL,
        "openai_configured": bool((settings.OPENAI_API_KEY or "").strip()),
        "groq_base_url": getattr(settings, "GROQ_BASE_URL", "https://api.groq.com/openai/v1"),
        "groq_chat_model": getattr(settings, "GROQ_CHAT_MODEL", "llama-3.3-70b-versatile"),
        "groq_configured": bool(groq_key),
        "anthropic_base_url": getattr(settings, "ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1"),
        "anthropic_chat_model": getattr(settings, "ANTHROPIC_CHAT_MODEL", "claude-sonnet-4-20250514"),
        "anthropic_configured": bool(anth_key),
        "active_llm_model": (
            settings.OPENAI_CHAT_MODEL
            if resolved == "openai"
            else getattr(settings, "GROQ_CHAT_MODEL", "")
            if resolved == "groq"
            else getattr(settings, "ANTHROPIC_CHAT_MODEL", "")
            if resolved == "anthropic"
            else settings.OLLAMA_MODEL
            if resolved == "ollama"
            else None
        ),
        "ollama_fallback_enabled": settings.OLLAMA_FALLBACK_ENABLED,
        "ollama_base_url": settings.OLLAMA_BASE_URL,
        "ollama_model": settings.OLLAMA_MODEL,
        "job_queue_enabled": settings.AGENTS_JOB_QUEUE_ENABLED,
        "job_queue": {
            "enabled": bool(settings.AGENTS_JOB_QUEUE_ENABLED),
            "queue_depth": jq_depth,
            "worker": jq_worker,
            "healthy": bool(settings.AGENTS_JOB_QUEUE_ENABLED and (jq_worker.get("ok") is True)),
        },
        "agents_smart_notify_enabled": settings.AGENTS_SMART_NOTIFY_ENABLED,
        "omni_graph_version": settings.OMNI_GRAPH_VERSION,
        "orchestration_pipeline": "goal → plan_dag → parallel_waves → replan_on_failure",
        "omni_plan_max_passes": settings.OMNI_PLAN_MAX_PASSES,
        "omni_hitl_pause_enabled": settings.OMNI_HITL_PAUSE_ENABLED,
        "omni_wait_event_redis_enabled": getattr(settings, "OMNI_WAIT_EVENT_REDIS", True),
        "redis_healthy": redis_ok,
        "redis_url_host": redis_host_port_hint(settings.REDIS_URL),
        "workflows_table_present": workflows_table_ok,
        "operational_alerts": operational_alerts,
        "operational_ok": len(operational_alerts) == 0,
        "local_dev_dependencies": dict(LOCAL_DEV_STACK_HINT),
        "infra": {
            "default_model": "external",
            "summary": (
                "You run Redis (REDIS_URL), Ollama and/or cloud LLM keys in real environments; "
                "the app does not provision production infra. "
                "Optional dev-only auto-compose can start docker-compose.dev.yml once at API startup — "
                "see dev_stack_bootstrap and OMNI_DEV_STACK_* settings."
            ),
            "dev_stack_auto_start_enabled": getattr(settings, "OMNI_DEV_STACK_AUTO_START", False),
            "dev_stack_bootstrap": get_last_dev_stack_bootstrap(),
        },
        "domain_policy": {
            "auto_approve_max_usd": getattr(settings, "AGENT_AUTO_APPROVE_MAX_USD", 10_000.0),
            "high_risk_score": getattr(settings, "AGENT_HIGH_RISK_SCORE", 0.72),
            "guardrails": "journal balance (finance), outbound HITL (market), fairness_notes (talent), exposure threshold",
        },
        "platform": {
            "omni_control_flow_api": "/api/v1/omni",
            "wait_event_coordinator": wait_backend,
            "agents_api": "/api/v1/agents",
            "capabilities": "/api/v1/agents/roadmap",
            "dataops_self_verify": "POST /api/v1/agents/dataops/self-verify",
            "dataops_pandas_sandbox": "POST /api/v1/agents/dataops/pandas-sandbox",
            "langgraph_demo": "POST /api/v1/agents/langgraph/run-demo",
            "langgraph_hitl": "POST /api/v1/agents/langgraph/hitl/start | .../hitl/resume",
        },
    }


@router.get("/roadmap")
async def agents_roadmap() -> Dict[str, Any]:
    """Product capability matrix: implemented vs planned (no secrets). Public."""
    return get_product_capability_matrix()


@router.get("/crm/capabilities")
async def crm_capabilities(
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    """Which CRM backends are attached for this deployment (master planner uses the same view)."""
    return {
        "providers": list_provider_ids(),
        "planner_attachment": attachment_block_for_master_agent(),
    }


class OmniFlowRunRequest(BaseModel):
    goal: str = Field(..., min_length=1)
    thread_id: str | None = Field(None, description="Thread / correlation id")
    image_data_url: str | None = Field(
        None,
        description="Optional milk-sample photo as data:image/...;base64,... URI",
    )


class RedactRequest(BaseModel):
    text: str


class InterruptResolveRequest(BaseModel):
    approved: bool
    note: str | None = Field(None, description="Optional approval/rejection note")


class NLQueryExecuteBody(BaseModel):
    question: str = Field(..., min_length=1, max_length=8000)


@router.post("/query/nl")
async def nl_query_execute(
    body: NLQueryExecuteBody,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Natural language → allowlisted structured query → rows (tenant-scoped)."""
    return await execute_nl_query(
        db,
        tenant_id=current_user["tenant_id"],
        question=body.question,
    )


@router.get("/interrupts/pending")
async def list_pending_interrupts(
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
    limit: int = 50,
    max_age_hours: Optional[int] = 168,
    include_stale: bool = False,
) -> Dict[str, Any]:
    """Persisted HITL gates awaiting approval (tenant-scoped).

    By default hides interrupts older than `max_age_hours` (7 days) — these
    are usually from abandoned runs and pollute the inbox forever. Pass
    `include_stale=true` (or `max_age_hours=0`) to see the full pending set.
    """
    effective_max_age = None if include_stale or (max_age_hours or 0) <= 0 else max_age_hours
    tenant_id = current_user["tenant_id"]
    rows = await list_pending_human_interrupts(
        db,
        tenant_id=tenant_id,
        limit=min(limit, 100),
        max_age_hours=effective_max_age,
    )
    counts = await count_pending_human_interrupts(
        db, tenant_id=tenant_id, max_age_hours=max_age_hours or 168
    )
    return {
        "items": [
            {
                "id": r.id,
                "thread_id": r.thread_id,
                "correlation_id": r.correlation_id,
                "goal": (r.goal or "")[:500],
                "interrupt_step_id": r.interrupt_step_id,
                "created_at": r.created_at.isoformat() if r.created_at else None,
            }
            for r in rows
        ],
        "counts": counts,
        "filters": {
            "max_age_hours": effective_max_age,
            "include_stale": include_stale,
        },
    }


@router.post("/interrupts/cleanup-stale")
async def cleanup_stale_interrupts(
    older_than_hours: int = 168,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Bulk-mark abandoned `pending` interrupts as `stale`.

    Hygiene for tenants where runs were abandoned without resolution.
    Returns the count of interrupts marked stale.
    """
    if older_than_hours < 1:
        raise HTTPException(
            status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="older_than_hours must be >= 1",
        )
    n = await mark_stale_human_interrupts(
        db,
        tenant_id=current_user["tenant_id"],
        older_than_hours=older_than_hours,
    )
    return {"ok": True, "marked_stale": n, "older_than_hours": older_than_hours}


@router.post("/interrupts/{interrupt_id}/resolve")
async def resolve_interrupt(
    interrupt_id: str,
    body: InterruptResolveRequest,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Approve or reject a paused DAG; on approve, execution continues until done or next gate."""
    return _lift_verdict_tier(
        await resume_omniflow_async(
            interrupt_id,
            body.approved,
            db=db,
            tenant_id=current_user["tenant_id"],
            user_id=current_user["user_id"],
            resolution_note=body.note,
        )
    )


@router.post("/run")
async def omniflow_run(
    body: OmniFlowRunRequest,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
    idempotency_key: Optional[str] = Header(None, alias="Idempotency-Key"),
) -> Dict[str, Any]:
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]
    if not rate_limit_allow(
        tenant_id, user_id, settings.AGENTS_RATE_LIMIT_PER_MINUTE
    ):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, detail="Agent rate limit exceeded"
        )
    if idempotency_key:
        cached = idempotency_get(tenant_id, idempotency_key)
        if cached is not None:
            return cached
    image_data_url = _validate_image_data_url(body.image_data_url)
    img_token = set_pending_image(image_data_url)
    try:
        result = await run_omniflow_async(
            body.goal,
            body.thread_id,
            db=db,
            tenant_id=tenant_id,
            user_id=user_id,
        )
        result = _lift_verdict_tier(result)
    except IntegrityError as e:
        await db.rollback()
        detail = str(e).lower()
        if "unique" in detail or "duplicate" in detail:
            raise HTTPException(
                status.HTTP_409_CONFLICT,
                detail="Duplicate run thread_id or unique constraint conflict",
            ) from e
        raise HTTPException(status.HTTP_500_INTERNAL_SERVER_ERROR, detail="Database integrity error") from e
    except SQLAlchemyError as e:
        await db.rollback()
        raise HTTPException(
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Database transaction error (rolled back)",
        ) from e
    finally:
        reset_pending_image(img_token)
        # Keep pooled connections clean after any run path (including swallowed internal errors).
        try:
            if db.in_transaction():
                await db.rollback()
        except Exception:
            pass
    if idempotency_key and result.get("done"):
        idempotency_set(tenant_id, idempotency_key, result)
    return result


_logger = logging.getLogger(__name__)

_STREAM_SENTINEL_RUN_DONE = "__omniflow_run_done__"
_STREAM_KEEPALIVE_SECONDS = 12.0


def _sse_frame(event: Dict[str, Any]) -> str:
    """Format a single event as a Server-Sent Events `data:` frame.

    Front-ends that consume `text/event-stream` (`EventSource`, fetch+
    `getReader`) split on blank lines. We emit one JSON-encoded event per
    frame and reserve the `event:` field for the event type so clients can
    `addEventListener('step.completed', …)` directly.
    """
    payload = json.dumps(event, default=str)
    event_type = str(event.get("event") or "message")
    return f"event: {event_type}\ndata: {payload}\n\n"


@router.post("/run/stream")
async def omniflow_run_stream(
    body: OmniFlowRunRequest,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    """Run a goal and stream live progress as Server-Sent Events.

    Event types (`event:` line):
      • `run.started`        — orchestration accepted, before plan is built
      • `plan.built`         — DAG emitted by the planner LLM
      • `plan.replanning`    — replan triggered after a step failure
      • `wave.started`       — a topological wave begins (with step_ids)
      • `step.started`       — a single step starts running
      • `step.completed`     — step result available (status, output_preview)
      • `step.failed`        — step raised (rare; replan kicks in)
      • `wave.completed`     — all steps in the wave finished
      • `interrupt.fired`    — HITL gate; the run pauses, interrupt_id follows in `run.paused`
      • `run.paused`         — final terminal event when the run is paused
      • `run.completed`      — final terminal event when the run is done
      • `run.failed`         — final terminal event on uncaught error
      • `:keepalive`         — comment frame every ~12s so proxies don't drop the socket
    """
    tenant_id = current_user["tenant_id"]
    user_id = current_user["user_id"]
    if not rate_limit_allow(tenant_id, user_id, settings.AGENTS_RATE_LIMIT_PER_MINUTE):
        raise HTTPException(
            status.HTTP_429_TOO_MANY_REQUESTS, detail="Agent rate limit exceeded"
        )

    queue: asyncio.Queue = asyncio.Queue(maxsize=512)

    async def emitter(event: Dict[str, Any]) -> None:
        try:
            await queue.put(event)
        except Exception:
            # Never propagate emitter failures into the orchestrator path.
            pass

    async def _orchestrate() -> None:
        token = set_run_event_emitter(emitter)
        await emitter(
            {
                "event": "run.started",
                "ts": datetime.now(timezone.utc).isoformat(),
                "thread_id": body.thread_id,
                "tenant_id": tenant_id,
                "goal_preview": body.goal[:300],
            }
        )
        image_data_url = _validate_image_data_url(body.image_data_url)
        img_token = set_pending_image(image_data_url)
        try:
            result = await run_omniflow_async(
                body.goal,
                body.thread_id,
                db=db,
                tenant_id=tenant_id,
                user_id=user_id,
            )
            result = _lift_verdict_tier(result)
        except Exception as e:  # noqa: BLE001 — terminal event mirrors any failure
            _logger.exception("omniflow_run_stream orchestration failed")
            await emitter(
                {
                    "event": "run.failed",
                    "ts": datetime.now(timezone.utc).isoformat(),
                    "error": str(e)[:400],
                    "thread_id": body.thread_id,
                }
            )
            await queue.put({"event": _STREAM_SENTINEL_RUN_DONE})
            try:
                if db.in_transaction():
                    await db.rollback()
            except Exception:
                pass
            reset_pending_image(img_token)
            reset_run_event_emitter(token)
            return
        finally:
            reset_pending_image(img_token)

        # Translate the final result into a terminal event.
        if result.get("pending_interrupt"):
            terminal = {
                "event": "run.paused",
                "ts": datetime.now(timezone.utc).isoformat(),
                "thread_id": result.get("thread_id"),
                "correlation_id": result.get("correlation_id"),
                "interrupt_id": result.get("interrupt_id"),
                "n_steps_executed": len(result.get("plan_results") or {}),
                "audit_entries": len(result.get("audit_trail") or []),
            }
        else:
            terminal = {
                "event": "run.completed",
                "ts": datetime.now(timezone.utc).isoformat(),
                "thread_id": result.get("thread_id"),
                "correlation_id": result.get("correlation_id"),
                "n_steps_executed": len(result.get("plan_results") or {}),
                "audit_entries": len(result.get("audit_trail") or []),
                "headline": (
                    (result.get("messages") or [{}])[-1].get("content", "")[:240]
                    if result.get("messages")
                    else ""
                ),
            }
        await emitter(terminal)
        await queue.put({"event": _STREAM_SENTINEL_RUN_DONE})
        try:
            if db.in_transaction():
                await db.rollback()
        except Exception:
            pass
        reset_run_event_emitter(token)

    async def event_stream() -> AsyncIterator[str]:
        task = asyncio.create_task(_orchestrate(), name="omniflow-stream-orchestrate")
        # Initial frame so the browser EventSource flips to OPEN immediately.
        yield ": stream open\n\n"
        try:
            while True:
                try:
                    ev = await asyncio.wait_for(queue.get(), timeout=_STREAM_KEEPALIVE_SECONDS)
                except asyncio.TimeoutError:
                    # SSE comment line keeps proxies (nginx, cloudflare) from idling out.
                    if task.done() and queue.empty():
                        break
                    yield ":keepalive\n\n"
                    continue
                if ev.get("event") == _STREAM_SENTINEL_RUN_DONE:
                    break
                yield _sse_frame(ev)
        finally:
            if not task.done():
                task.cancel()
                try:
                    await task
                except (asyncio.CancelledError, Exception):
                    pass

    headers = {
        "Cache-Control": "no-cache, no-transform",
        "Connection": "keep-alive",
        "X-Accel-Buffering": "no",
    }
    return StreamingResponse(
        event_stream(),
        media_type="text/event-stream",
        headers=headers,
    )


@router.post("/run/async")
async def omniflow_run_async(
    body: OmniFlowRunRequest,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    """Enqueue durable run (worker process executes via Redis BLPOP)."""
    jid = enqueue_agent_run(
        tenant_id=current_user["tenant_id"],
        user_id=current_user["user_id"],
        goal=body.goal,
        thread_id=body.thread_id,
    )
    if not jid:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Job queue unavailable (Redis or AGENTS_JOB_QUEUE_ENABLED=false)",
        )
    return {"job_id": jid, "status": "queued"}


@router.get("/jobs/{job_id}")
async def agent_job_status(
    job_id: str,
    current_user: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    data = get_job(job_id)
    if not data:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Unknown job")
    if data.get("tenant_id") != current_user["tenant_id"]:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail="Job belongs to another tenant")
    out = dict(data)
    if out.get("result_json"):
        try:
            out["result"] = json.loads(out["result_json"])
        except json.JSONDecodeError:
            out["result"] = None
        del out["result_json"]
    return out


@router.get("/audit")
async def omniflow_audit(
    n: int = 20,
    _: dict = Depends(require_agents_permission("agents:audit:view")),
) -> Dict[str, Any]:
    return {"entries": get_audit_trail(n)}


@router.post("/redact")
async def omniflow_redact(
    body: RedactRequest,
    _: dict = Depends(require_agents_permission("agents:audit:view")),
) -> Dict[str, str]:
    return {"redacted": redact_pii(body.text)}


@router.post("/outcomes")
async def ingest_agent_outcome(
    body: AgentOutcomeWebhook,
    _: dict = Depends(require_agents_permission("agents:webhook:ingest")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, bool]:
    await record_outcome(
        db,
        tenant_id=body.tenant_id,
        correlation_id=body.correlation_id,
        agent=body.agent,
        correct=body.correct,
        metadata=body.metadata,
    )
    return {"ok": True}


@router.post("/outcomes/hook")
async def ingest_agent_outcome_hmac(
    request: Request,
    db: AsyncSession = Depends(get_db),
    x_signature: Optional[str] = Header(None, alias="X-OmniFlow-Signature"),
) -> Dict[str, bool]:
    """
    External systems (no JWT): raw JSON body + HMAC when AGENTS_WEBHOOK_SECRET is set.
    """
    raw = await request.body()
    if not verify_webhook_signature(raw, x_signature):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid webhook signature")
    try:
        body = AgentOutcomeWebhook.model_validate_json(raw.decode("utf-8"))
    except Exception as e:
        raise HTTPException(status.HTTP_400_BAD_REQUEST, detail=str(e)) from e
    await record_outcome(
        db,
        tenant_id=body.tenant_id,
        correlation_id=body.correlation_id,
        agent=body.agent,
        correct=body.correct,
        metadata=body.metadata,
    )
    return {"ok": True}


class DataOpsSelfVerifyRequest(BaseModel):
    plan_text: str = Field(..., min_length=1, max_length=8000)
    python_expr: str = Field(..., min_length=1, max_length=8000)
    sample_data: Dict[str, Any] = Field(default_factory=dict)
    expectation_hint: str | None = Field(None, max_length=2000)


@router.post("/dataops/self-verify")
async def dataops_self_verify_route(
    body: DataOpsSelfVerifyRequest,
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    """Plan → execute Python expression on `data` → LLM JSON verifier."""
    from src.agents.dataops_pipeline import run_dataops_self_verify

    return await run_dataops_self_verify(
        plan_text=body.plan_text,
        python_expr=body.python_expr,
        sample_data=body.sample_data,
        expectation_hint=body.expectation_hint,
    )


class LangGraphDemoRequest(BaseModel):
    message: str = Field("ping", max_length=2000)


@router.post("/langgraph/run-demo")
async def langgraph_run_demo(
    body: LangGraphDemoRequest,
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    """Minimal LangGraph StateGraph (plan → execute → verify) for optional runtime."""
    if not getattr(settings, "LANGGRAPH_RUNTIME_ENABLED", True):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LANGGRAPH_RUNTIME_ENABLED is false",
        )
    from src.agents.langgraph_runner import run_langgraph_demo

    return run_langgraph_demo(body.message)


class LangGraphHitlStartBody(BaseModel):
    goal: str = Field(..., min_length=1, max_length=8000)
    thread_id: str | None = Field(None, max_length=128)


class LangGraphHitlResumeBody(BaseModel):
    thread_id: str = Field(..., min_length=4, max_length=128)
    approved: bool
    note: str | None = Field(None, max_length=500)


@router.post("/langgraph/hitl/start")
async def langgraph_hitl_start(
    body: LangGraphHitlStartBody,
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    if not getattr(settings, "LANGGRAPH_RUNTIME_ENABLED", True):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LANGGRAPH_RUNTIME_ENABLED is false",
        )
    from src.agents.langgraph_hitl import hitl_start

    return hitl_start(goal=body.goal, thread_id=body.thread_id)


@router.post("/langgraph/hitl/resume")
async def langgraph_hitl_resume(
    body: LangGraphHitlResumeBody,
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    if not getattr(settings, "LANGGRAPH_RUNTIME_ENABLED", True):
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="LANGGRAPH_RUNTIME_ENABLED is false",
        )
    from src.agents.langgraph_hitl import hitl_resume

    return hitl_resume(
        thread_id=body.thread_id,
        approved=body.approved,
        note=body.note,
    )


class DataOpsPandasSandboxBody(BaseModel):
    transform_source: str = Field(..., min_length=10, max_length=24000)
    rows: list[dict[str, Any]] = Field(default_factory=list)


@router.post("/dataops/pandas-sandbox")
async def dataops_pandas_sandbox_route(
    body: DataOpsPandasSandboxBody,
    _: dict = Depends(require_agents_permission("agents:graph:run")),
) -> Dict[str, Any]:
    from src.agents.dataops_pandas import run_pandas_sandbox

    return await run_pandas_sandbox(
        transform_source=body.transform_source,
        rows=body.rows,
        timeout_sec=float(getattr(settings, "DATAOPS_PANDAS_TIMEOUT_SEC", 12.0)),
    )


@router.post("/metrics/refresh")
async def refresh_agent_metrics(
    current_user: dict = Depends(require_agents_permission("agents:metrics:refresh")),
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """Recompute τ / accuracy posteriors for this tenant only."""
    return await refresh_all_thresholds_empirical_bayes(
        db,
        tenant_id=current_user["tenant_id"],
        window_days=settings.AGENT_OUTCOMES_WINDOW_DAYS,
    )
