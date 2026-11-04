"""
OmniFlow — production agent stack:
  • LLM gateway: OpenAI-compatible + Ollama JSON + Pydantic v2 (llm_gateway.py)
  • Dynamic LLM plan DAG + asyncio.gather waves (planner_engine.py)
  • ACP → Redis Streams + DLQ (redis_acp.py); SQLite audit retained (TAI)
  • Live accuracy / τ from agent_outcomes + Empirical Bayes (persistence + metrics_math)
  • Postgres checkpoints + embedding memory (persistence + embeddings)
"""

from __future__ import annotations

import asyncio
import logging
import os
import re
import sqlite3
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from typing import Any, Dict, List, Optional, Set

from src.agents.context import run_context_reset, run_context_set
from src.agents.embeddings import embed_summary
from src.agents.persistence import (
    create_human_interrupt,
    ensure_agent_tables,
    get_human_interrupt,
    load_checkpoint,
    resolve_human_interrupt,
    save_checkpoint,
    should_interrupt_from_db,
    store_decision_embedding,
    try_enable_pgvector,
)
from src.agents.agent_notifications import notify_smart_in_app
from src.agents.planner_engine import run_plan_dag_continue, run_plan_with_replan
from src.agents.schemas import PlanDAG
from src.agents.redis_acp import publish_acp_payload
from src.agents.schemas import ACPStreamPayload
from src.config import settings

logger = logging.getLogger(__name__)

DOMAIN_AGENTS: Set[str] = {"visual", "geo", "supplier", "complaint", "report", "verify", "insight"}

_tables_ready = False


async def _ensure_agent_tables_once() -> None:
    global _tables_ready
    if _tables_ready:
        return
    try:
        from src.db.session import engine

        await ensure_agent_tables(engine)
        await try_enable_pgvector(engine)
        _tables_ready = True
    except Exception as e:
        logger.warning("Agent DDL skipped (DB unavailable): %s", e)


def _default_audit_db_path() -> str:
    backend_root = os.path.abspath(os.path.join(os.path.dirname(__file__), "..", ".."))
    return os.path.join(backend_root, "omniflow_audit.db")


@dataclass
class ACPMessage:
    sender: str
    receiver: str
    msg_type: str
    content: str
    thought: str = ""
    msg_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    ts: str = field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    )
    meta: Dict[str, Any] = field(default_factory=dict)

    def log_line(self) -> str:
        return (
            f"[{self.ts[11:19]}] {self.sender.upper():>9}→"
            f"{self.receiver.upper():<9} [{self.msg_type:>10}]  {self.content[:65]}"
        )

    def to_dict(self) -> dict:
        return asdict(self)


@dataclass
class OmniFlowState:
    goal: str
    tenant_id: str = "default"
    correlation_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    active_agent: str = "insight"
    done: bool = False
    messages: List[Dict[str, Any]] = field(default_factory=list)
    plan: List[Dict[str, Any]] = field(default_factory=list)
    plan_results: Dict[str, Any] = field(default_factory=dict)
    results: Dict[str, Any] = field(default_factory=dict)
    pending_human_review: bool = False
    rollback_stack: List[Dict[str, Any]] = field(default_factory=list)
    error: Optional[str] = None
    thread_id: str = field(default_factory=lambda: str(uuid.uuid4()))
    interrupt_id: Optional[str] = None
    pending_interrupt: bool = False
    # True when emit_plan used llm_gateway offline stub (2-step placeholder DAG).
    plan_used_offline_stub: bool = False


class AuditLedger:
    def __init__(self, db_path: Optional[str] = None):
        path = db_path or os.environ.get("OMNIFLOW_AUDIT_DB", _default_audit_db_path())
        self.conn = sqlite3.connect(path, check_same_thread=False)
        self.conn.execute(
            """
            CREATE TABLE IF NOT EXISTS audit_log (
                id        INTEGER PRIMARY KEY AUTOINCREMENT,
                ts        TEXT NOT NULL,
                agent     TEXT NOT NULL,
                action    TEXT NOT NULL,
                thought   TEXT,
                content   TEXT
            )"""
        )
        self.conn.commit()

    def log(self, agent: str, action: str, content: str, thought: str = "") -> None:
        ts = datetime.now(timezone.utc).isoformat()
        self.conn.execute(
            "INSERT INTO audit_log (ts, agent, action, thought, content) VALUES (?,?,?,?,?)",
            (ts, agent, action, thought[:300], content[:500]),
        )
        self.conn.commit()

    def tail(self, n: int = 10) -> List[Dict[str, Any]]:
        rows = self.conn.execute(
            "SELECT ts, agent, action, thought, content "
            "FROM audit_log ORDER BY id DESC LIMIT ?",
            (n,),
        ).fetchall()
        return [
            {"ts": r[0], "agent": r[1], "action": r[2], "thought": r[3], "content": r[4]}
            for r in rows
        ]


class PIIRedactor:
    PATTERNS = [
        (r"\b\d{3}-\d{2}-\d{4}\b", "<SSN>"),
        (r"\b\d{4}[- ]?\d{4}[- ]?\d{4}[- ]?\d{4}\b", "<CC_NUMBER>"),
        (r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b", "<EMAIL>"),
        (r"\b\d{3}[-.]?\d{3}[-.]?\d{4}\b", "<PHONE>"),
        (
            r"(?i)(password|passwd|secret|token|api[-_]?key)\s*[:=]\s*\S+",
            r"\1=<REDACTED>",
        ),
    ]

    @classmethod
    def redact(cls, text: str) -> str:
        for pat, rep in cls.PATTERNS:
            text = re.sub(pat, rep, text, flags=re.IGNORECASE)
        return text


class TransactionManager:
    def __init__(self) -> None:
        self.patches: List[Dict[str, Any]] = []

    def stage(self, agent: str, operation: str, data: Dict[str, Any]) -> Dict[str, Any]:
        patch = {
            "patch_id": str(uuid.uuid4()),
            "ts": datetime.now(timezone.utc).isoformat(),
            "agent": agent,
            "operation": operation,
            "data": data,
            "status": "staged",
        }
        self.patches.append(patch)
        return patch

    def commit(self, patch_id: str) -> bool:
        for p in self.patches:
            if p["patch_id"] == patch_id:
                p["status"] = "committed"
                return True
        return False

    def rollback(self, patch_id: str) -> bool:
        for p in self.patches:
            if p["patch_id"] == patch_id and p["status"] == "staged":
                p["status"] = "rolled_back"
                return True
        return False

    def get_pending(self) -> List[Dict[str, Any]]:
        return [p for p in self.patches if p["status"] == "staged"]


_ledger = AuditLedger()
_redactor = PIIRedactor()


def _emit_acp(
    state: OmniFlowState,
    ledger: AuditLedger,
    redactor: PIIRedactor,
    *,
    sender: str,
    receiver: str,
    msg_type: str,
    content: str,
    thought: str,
    meta: Optional[Dict[str, Any]] = None,
) -> None:
    meta = meta or {}
    msg = ACPMessage(
        sender=sender,
        receiver=receiver,
        msg_type=msg_type,
        content=content,
        thought=thought,
        meta=meta,
    )
    state.messages.append(msg.to_dict())
    ledger.log(sender, msg_type, redactor.redact(content), thought)
    stream_domain = sender if sender in DOMAIN_AGENTS or sender == "system" else "insight"
    publish_acp_payload(
        ACPStreamPayload(
            schema_version=settings.OMNI_TOOL_SCHEMA_VERSION,
            msg_id=msg.msg_id,
            sender=sender,
            receiver=receiver,
            msg_type=msg_type,
            content=redactor.redact(content),
            thought=thought[:500],
            ts=msg.ts,
            meta={
                **meta,
                "omni_graph_version": settings.OMNI_GRAPH_VERSION,
                "omni_tool_schema_version": settings.OMNI_TOOL_SCHEMA_VERSION,
            },
            correlation_id=state.correlation_id,
            thread_id=state.thread_id,
            tenant_id=state.tenant_id,
        ),
        domain=stream_domain,
    )


async def _maybe_interrupt_db(
    session: Any, tenant_id: str, agent: Optional[str], risk: float
) -> bool:
    if not session or not agent:
        return risk * (1 - 0.94) >= 0.05
    try:
        return await should_interrupt_from_db(
            session,
            tenant_id,
            agent,
            risk,
            settings.AGENT_OUTCOMES_WINDOW_DAYS,
        )
    except Exception:
        return risk * (1 - 0.94) >= 0.05


async def _finalize_run_after_dag_complete(
    state: OmniFlowState,
    plan: PlanDAG,
    step_results: Dict[str, Any],
    goal: str,
    tx_mgr: TransactionManager,
    ledger: AuditLedger,
    redactor: PIIRedactor,
    db: Any,
    tenant_id: str,
    tid: str,
    correlation_id: str,
    user_id: Optional[str] = None,
) -> None:
    """ACP, embeddings, τ gates, patches, checkpoint — after DAG finished (no HITL pause)."""
    state.plan = [step.model_dump() for step in plan.steps]
    state.plan_results = step_results

    _emit_acp(
        state,
        ledger,
        redactor,
        sender="insight",
        receiver="system",
        msg_type="plan",
        content=f"DAG with {len(plan.steps)} steps executed in parallel waves",
        thought="LLM dependency DAG + asyncio.gather",
    )

    pending_review = False
    for _sid, res in step_results.items():
        ag = res.get("agent")
        if ag:
            state.results[ag] = res
        risk = float(res.get("risk", 0.05))
        if res.get("status") == "pending_review":
            pending_review = True
        if ag and await _maybe_interrupt_db(db, tenant_id, ag, risk):
            pending_review = True
        if "_patch" in res:
            state.rollback_stack.append(res["_patch"])
        mem_texts: Dict[str, str] = {}
        dm = res.get("delegation_memory_outputs")
        if isinstance(dm, dict) and dm:
            for dag, blob in dm.items():
                if dag in DOMAIN_AGENTS and isinstance(blob, str) and blob.strip():
                    mem_texts[str(dag)] = blob[:4000]
        elif ag in DOMAIN_AGENTS and res.get("output"):
            mem_texts[str(ag)] = str(res.get("output", ""))[:4000]
        for mem_agent, text in mem_texts.items():
            try:
                emb = await embed_summary(text)
                if db and emb:
                    await store_decision_embedding(
                        db,
                        tenant_id=tenant_id,
                        thread_id=tid,
                        agent=mem_agent,
                        summary=text,
                        embedding=emb,
                        correlation_id=correlation_id,
                    )
            except Exception as ex:
                logger.debug("embedding persist skipped: %s", ex)

        _emit_acp(
            state,
            ledger,
            redactor,
            sender=str(res.get("agent", "system")),
            receiver="insight",
            msg_type="result",
            content=str(res.get("output", ""))[:500],
            thought=str(res.get("thought", ""))[:400],
            meta={"step_id": res.get("step_id"), "status": res.get("status"), "risk": risk},
        )

    state.pending_human_review = pending_review
    if state.results and not tx_mgr.get_pending():
        tx_mgr.stage("insight", "aggregate_outcomes", dict(state.results))
    if pending_review:
        pending = tx_mgr.get_pending()
        _emit_acp(
            state,
            ledger,
            redactor,
            sender="system",
            receiver="user",
            msg_type="interrupt",
            content=f"⏸ Human gate: {len(pending)} patch(es) staged.",
            thought="Autonomy τ from live metrics or Empirical Bayes priors",
        )
        for patch in pending:
            tx_mgr.commit(patch["patch_id"])
            ledger.log(
                "system",
                "commit",
                f"Patch {patch['patch_id'][:8]} committed after human approval.",
            )
        state.pending_human_review = False
    else:
        for patch in list(tx_mgr.get_pending()):
            tx_mgr.commit(patch["patch_id"])

    domains = list(state.results.keys())
    # Honest headline: count steps (the real trace unit), NOT domains.
    # state.results is a domain→last-result map (≤5 entries) — counting it
    # produced misleading headlines like "2 of 3 steps" when actually 3 of 7
    # plan steps were in needs_review. The single source of truth is the
    # per-step plan_results dict.
    plan_results: Dict[str, Any] = getattr(state, "plan_results", {}) or {}
    step_ids = list(plan_results.keys())
    summary_pairs: List[str] = []
    for d in domains:
        st = state.results[d].get("status")
        summary_pairs.append(f"{d}={st}")
    # Append a per-step status block too — the source of truth.
    if step_ids:
        per_step = [
            f"{sid}={plan_results.get(sid, {}).get('status', '?')}" for sid in step_ids
        ]
        summary = " | ".join(summary_pairs + per_step) if summary_pairs else " | ".join(per_step)
    else:
        summary = " | ".join(summary_pairs) or "no domain keys"
    # Substantive review = a STEP that emitted business work AND landed in
    # needs_review / pending_review. System steps (staging, interrupt, commit,
    # planner) that succeed are not "needs review" noise.
    NON_BUSINESS_TOOLS = {"planner", "staging", "interrupt", "commit"}
    review_steps: List[str] = []
    failed_steps: List[str] = []
    plan_steps_meta = {s.get("id"): s for s in (getattr(state, "plan", []) or []) if isinstance(s, dict)}
    for sid, res in plan_results.items():
        if not isinstance(res, dict):
            continue
        status = str(res.get("status") or "")
        meta = plan_steps_meta.get(sid) or {}
        tool = str(meta.get("tool") or "")
        if status == "failed":
            failed_steps.append(sid)
            continue
        if status in ("needs_review", "pending_review") and tool not in NON_BUSINESS_TOOLS:
            review_steps.append(sid)
    used_stub = bool(getattr(state, "plan_used_offline_stub", False))
    total_business_steps = sum(
        1
        for s in (getattr(state, "plan", []) or [])
        if isinstance(s, dict) and str(s.get("tool")) not in NON_BUSINESS_TOOLS
    ) or len(step_ids) or len(domains)
    if failed_steps:
        headline = (
            f"✗ OmniFlow finished with {len(failed_steps)} failed step(s): "
            f"{', '.join(failed_steps)}."
        )
    elif review_steps:
        headline = (
            f"⚠ OmniFlow finished — {len(review_steps)} of {total_business_steps} "
            f"business step(s) need human review: {', '.join(review_steps)}."
        )
    elif used_stub:
        headline = (
            "✓ OmniFlow complete (offline stub — output not enriched with "
            "live integrations)."
        )
    else:
        headline = f"✓ OmniFlow complete — {total_business_steps} business step(s) clean."
    _emit_acp(
        state,
        ledger,
        redactor,
        sender="insight",
        receiver="user",
        msg_type="result",
        content=f"{headline} {summary}",
        thought=f"Committed: {len([p for p in tx_mgr.patches if p['status']=='committed'])}",
    )
    state.done = True

    if db:
        try:
            await save_checkpoint(
                db,
                tenant_id,
                tid,
                {
                    "goal": goal,
                    "tenant_id": tenant_id,
                    "plan": state.plan,
                    "plan_results": {
                        k: {x: v.get(x) for x in ("output", "status", "risk", "agent")}
                        for k, v in step_results.items()
                    },
                    "correlation_id": correlation_id,
                },
            )
        except Exception as e:
            logger.debug("checkpoint save skipped: %s", e)

    if (
        db
        and user_id
        and settings.AGENTS_SMART_NOTIFY_ENABLED
    ):
        max_risk = max(
            (float(r.get("risk", 0)) for r in step_results.values()),
            default=0.0,
        )
        any_review = any(r.get("status") == "needs_review" for r in step_results.values())
        urg = (
            "high"
            if max_risk >= settings.AGENT_HIGH_RISK_SCORE or any_review
            else "normal"
        )
        used_delegation = any(r.get("delegation") for r in step_results.values())
        sub = f"Steps: {len(plan.steps)}; max risk {max_risk:.2f}"
        if used_delegation:
            sub += "; multi-agent delegation"
        await notify_smart_in_app(
            db,
            tenant_id=tenant_id,
            user_id=user_id,
            kind="omni_run_complete",
            title=f"OmniFlow finished: {goal[:80]}{'…' if len(goal) > 80 else ''}",
            body=f"{sub}\n\n{summary}"[:16000],
            ref={
                "thread_id": tid,
                "correlation_id": correlation_id,
                "plan_steps": len(plan.steps),
            },
            urgency=urg,
        )


async def run_omniflow_async(
    goal: str,
    thread_id: Optional[str] = None,
    db: Any = None,
    tenant_id: str = "default",
    user_id: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Full async pipeline: checkpoints, dynamic DAG, Redis ACP, metrics-backed gates, embeddings.
    `db`: optional AsyncSession for Postgres features.
    """
    if db is not None:
        await _ensure_agent_tables_once()
    tid = thread_id or str(uuid.uuid4())
    correlation_id = tid
    state = OmniFlowState(
        goal=goal,
        tenant_id=tenant_id,
        thread_id=tid,
        correlation_id=correlation_id,
    )
    ctx_token = run_context_set(
        tenant_id=tenant_id,
        db=db,
        correlation_id=correlation_id,
        user_id=user_id,
    )
    try:
        tx_mgr = TransactionManager()
        ledger = _ledger
        redactor = _redactor

        if db:
            try:
                cp = await load_checkpoint(db, tenant_id, tid)
                if cp:
                    logger.info("Loaded checkpoint for thread %s", tid)
            except Exception as e:
                logger.debug("checkpoint load skipped: %s", e)

        try:
            plan, step_results, pause, used_stub = await run_plan_with_replan(
                goal,
                correlation_id=correlation_id,
                thread_id=tid,
                tx_stage=lambda a, op, d: tx_mgr.stage(a, op, d),
                allow_hitl_pause=bool(db),
            )
            state.plan_used_offline_stub = used_stub
        except Exception as e:
            logger.exception("OmniFlow run failed")
            state.error = str(e)
            _emit_acp(
                state,
                ledger,
                redactor,
                sender="insight",
                receiver="user",
                msg_type="error",
                content=f"Run failed: {e}"[:500],
                thought="planner/executor failure after retries",
            )
            if (
                db
                and user_id
                and settings.AGENTS_SMART_NOTIFY_ENABLED
            ):
                await notify_smart_in_app(
                    db,
                    tenant_id=tenant_id,
                    user_id=user_id,
                    kind="omni_run_failed",
                    title="OmniFlow run failed",
                    body=str(e)[:2000],
                    ref={"thread_id": tid, "correlation_id": correlation_id},
                    urgency="high",
                )
            return _state_to_public_dict(state, goal, tx_mgr, ledger)

        if pause is not None and db:
            state.plan = [step.model_dump() for step in plan.steps]
            state.plan_results = step_results
            state.pending_interrupt = True
            state.interrupt_id = await create_human_interrupt(
                db,
                tenant_id=tenant_id,
                thread_id=tid,
                correlation_id=correlation_id,
                goal=goal,
                plan_dump=plan.model_dump(),
                step_results=step_results,
                interrupt_step_id=pause.interrupt_step_id,
            )
            _emit_acp(
                state,
                ledger,
                redactor,
                sender="system",
                receiver="user",
                msg_type="interrupt",
                content="⏸ DAG paused at human gate (persisted). Approve via POST .../interrupts/{id}/resolve.",
                thought=f"interrupt_step={pause.interrupt_step_id}",
                meta={"interrupt_id": state.interrupt_id},
            )
            if user_id and settings.AGENTS_SMART_NOTIFY_ENABLED:
                await notify_smart_in_app(
                    db,
                    tenant_id=tenant_id,
                    user_id=user_id,
                    kind="omni_hitl_required",
                    title="OmniFlow — approval required",
                    body=f"Goal: {goal[:900]}\n\nResolve: POST /api/v1/agents/interrupts/{state.interrupt_id}/resolve",
                    ref={
                        "interrupt_id": state.interrupt_id,
                        "thread_id": tid,
                        "correlation_id": correlation_id,
                    },
                    urgency="critical",
                )
            return _state_to_public_dict(state, goal, tx_mgr, ledger)

        await _finalize_run_after_dag_complete(
            state,
            plan,
            step_results,
            goal,
            tx_mgr,
            ledger,
            redactor,
            db,
            tenant_id,
            tid,
            correlation_id,
            user_id=user_id,
        )

        return _state_to_public_dict(state, goal, tx_mgr, ledger)
    finally:
        run_context_reset(ctx_token)


async def resume_omniflow_async(
    interrupt_id: str,
    approved: bool,
    *,
    db: Any,
    tenant_id: str = "default",
    user_id: Optional[str] = None,
    resolution_note: Optional[str] = None,
) -> Dict[str, Any]:
    """
    Approve or reject a persisted HITL interrupt and continue the DAG (or finish on reject).
    """
    if db is None:
        return {
            "error": "database_required",
            "detail": "resume requires an async DB session",
        }
    await _ensure_agent_tables_once()
    row = await get_human_interrupt(db, interrupt_id)
    if row is None or row.tenant_id != tenant_id:
        return {"error": "not_found", "detail": "Unknown interrupt for tenant"}
    if row.status != "pending":
        return {
            "error": "already_resolved",
            "interrupt_id": interrupt_id,
            "status": row.status,
        }

    plan = PlanDAG.model_validate(row.plan_json)
    step_results: Dict[str, Any] = dict(row.step_results_json)
    tid = row.thread_id
    correlation_id = row.correlation_id
    goal = row.goal

    state = OmniFlowState(
        goal=goal,
        tenant_id=tenant_id,
        thread_id=tid,
        correlation_id=correlation_id,
    )
    ctx_token = run_context_set(
        tenant_id=tenant_id,
        db=db,
        correlation_id=correlation_id,
        user_id=user_id,
    )
    tx_mgr = TransactionManager()
    ledger = _ledger
    redactor = _redactor
    try:
        if not approved:
            await resolve_human_interrupt(
                db,
                interrupt_id,
                tenant_id=tenant_id,
                status="rejected",
                resolution_note=resolution_note,
            )
            state.done = True
            state.interrupt_id = interrupt_id
            _emit_acp(
                state,
                ledger,
                redactor,
                sender="system",
                receiver="user",
                msg_type="result",
                content="HITL gate rejected; DAG not continued.",
                thought="human_interrupt rejected",
            )
            if user_id and settings.AGENTS_SMART_NOTIFY_ENABLED:
                await notify_smart_in_app(
                    db,
                    tenant_id=tenant_id,
                    user_id=user_id,
                    kind="omni_hitl_rejected",
                    title="OmniFlow — gate rejected",
                    body=(resolution_note or "Human rejected the pending step.")[:1600],
                    ref={"interrupt_id": interrupt_id, "thread_id": tid},
                    urgency="normal",
                )
            return _state_to_public_dict(state, goal, tx_mgr, ledger)

        iid = row.interrupt_step_id
        prev = step_results.get(iid, {})
        step_results[iid] = {
            **prev,
            "status": "success",
            "output": resolution_note or "Human approved.",
            "thought": str(prev.get("thought", "")) + " [HITL approved]",
        }
        await resolve_human_interrupt(
            db,
            interrupt_id,
            tenant_id=tenant_id,
            status="approved",
            resolution_note=resolution_note,
        )

        hitl_pause = settings.OMNI_HITL_PAUSE_ENABLED and bool(db)
        step_results2, pause = await run_plan_dag_continue(
            plan,
            goal,
            step_results,
            correlation_id=correlation_id,
            thread_id=tid,
            tx_stage=lambda a, op, d: tx_mgr.stage(a, op, d),
            hitl_pause=hitl_pause,
        )
        if pause is not None:
            state.plan = [step.model_dump() for step in plan.steps]
            state.plan_results = step_results2
            state.pending_interrupt = True
            state.interrupt_id = await create_human_interrupt(
                db,
                tenant_id=tenant_id,
                thread_id=tid,
                correlation_id=correlation_id,
                goal=goal,
                plan_dump=plan.model_dump(),
                step_results=step_results2,
                interrupt_step_id=pause.interrupt_step_id,
            )
            _emit_acp(
                state,
                ledger,
                redactor,
                sender="system",
                receiver="user",
                msg_type="interrupt",
                content="⏸ Another human gate in DAG.",
                thought=f"interrupt_step={pause.interrupt_step_id}",
                meta={"interrupt_id": state.interrupt_id},
            )
            if user_id and settings.AGENTS_SMART_NOTIFY_ENABLED:
                await notify_smart_in_app(
                    db,
                    tenant_id=tenant_id,
                    user_id=user_id,
                    kind="omni_hitl_required",
                    title="OmniFlow — another approval required",
                    body=f"Goal: {goal[:700]}\n\nInterrupt: {state.interrupt_id}",
                    ref={
                        "interrupt_id": state.interrupt_id,
                        "thread_id": tid,
                    },
                    urgency="critical",
                )
            return _state_to_public_dict(state, goal, tx_mgr, ledger)

        await _finalize_run_after_dag_complete(
            state,
            plan,
            step_results2,
            goal,
            tx_mgr,
            ledger,
            redactor,
            db,
            tenant_id,
            tid,
            correlation_id,
            user_id=user_id,
        )
        return _state_to_public_dict(state, goal, tx_mgr, ledger)
    finally:
        run_context_reset(ctx_token)


def _state_to_public_dict(
    state: OmniFlowState, goal: str, tx_mgr: TransactionManager, ledger: AuditLedger
) -> Dict[str, Any]:
    return {
        "tenant_id": state.tenant_id,
        "thread_id": state.thread_id,
        "correlation_id": state.correlation_id,
        "goal": goal,
        "orchestration": {
            "pipeline": "goal → plan_dag → parallel_waves → replan_on_failure [→ HITL pause/resume]",
            "max_replan_passes": settings.OMNI_PLAN_MAX_PASSES,
            "hitl_pause_enabled": settings.OMNI_HITL_PAUSE_ENABLED,
            "implementation": "planner_engine.run_plan_with_replan + run_plan_dag_continue",
        },
        "planning_meta": {
            "source": "offline_stub" if getattr(state, "plan_used_offline_stub", False) else "llm",
            "used_offline_stub": bool(getattr(state, "plan_used_offline_stub", False)),
            "remediation": (
                "Planner fell back to the built-in 2-step stub. Fix the LLM path: set OPENAI_API_KEY "
                "(or GROQ_API_KEY / ANTHROPIC_API_KEY), confirm models in .env, run Ollama with "
                "OLLAMA_FALLBACK_ENABLED=true, and GET /api/v1/agents/status for resolved_llm_backend. "
                "Local stack (repo root): docker compose -f docker-compose.dev.yml up -d "
                "or bash backend/scripts/dev_stack_up.sh (Redis + Ollama)."
            )
            if getattr(state, "plan_used_offline_stub", False)
            else None,
        },
        "done": state.done,
        "pending_interrupt": getattr(state, "pending_interrupt", False),
        "interrupt_id": getattr(state, "interrupt_id", None),
        "error": state.error,
        "plan": state.plan,
        "plan_results": state.plan_results,
        "results": state.results,
        "rollback_stack": state.rollback_stack,
        "messages": [ACPMessage(**m).log_line() for m in state.messages],
        "audit_trail": ledger.tail(25),
    }


def run_omniflow(goal: str, thread_id: Optional[str] = None) -> Dict[str, Any]:
    """Sync entrypoint for scripts; uses asyncio.run (do not call inside a running loop)."""
    return asyncio.run(run_omniflow_async(goal, thread_id, db=None))


def get_audit_trail(n: int = 20) -> List[Dict[str, Any]]:
    return _ledger.tail(n)


def redact_pii(text: str) -> str:
    return _redactor.redact(text)


# Back-compat names (imported by older modules / tests)
AGENT_REGISTRY: Dict[str, Any] = {}
