"""Async control-flow executor: branch, loop, parallel, wait_event, retry, SLA, safe code."""

from __future__ import annotations

import asyncio
import json
import logging
from datetime import datetime, timezone
from typing import Any, Callable, Dict, List, Optional

from simpleeval import SimpleEval, simple_eval

try:
    from py_mini_racer import MiniRacer
except ImportError:
    MiniRacer = None  # type: ignore[misc, assignment]

from src.config import settings
from src.workflow.omni_dsl import WorkflowGraph
from src.workflow.wait_event_bus import signal_local_only, wait_for_external_signal

logger = logging.getLogger(__name__)


def signal_wait_event(key: str) -> None:
    """Same-process signal only. Prefer POST /api/v1/omni/events/signal for Redis-backed wake."""
    signal_local_only(key)


class OmniExecutor:
    """
    Executes a WorkflowGraph. Mutates `state` and appends to `trace`.
    `on_sla_breach` is called with (node_id, escalation_target, run_context).
    """

    def __init__(
        self,
        graph: WorkflowGraph,
        *,
        state: Optional[Dict[str, Any]] = None,
        trace: Optional[List[Dict[str, Any]]] = None,
        max_steps: int = 10_000,
        on_sla_breach: Optional[Callable[..., Any]] = None,
        sla_context: Optional[Dict[str, Any]] = None,
        tenant_id: Optional[str] = None,
        prefer_redis_wait: Optional[bool] = None,
    ) -> None:
        self.graph = graph
        self.state = state if state is not None else {}
        self.trace = trace if trace is not None else []
        self.max_steps = max_steps
        self._steps = 0
        self.on_sla_breach = on_sla_breach
        self.sla_context = sla_context or {}
        self.tenant_id = tenant_id or "default"
        if prefer_redis_wait is None:
            prefer_redis_wait = bool(getattr(settings, "OMNI_WAIT_EVENT_REDIS", True))
        self.prefer_redis_wait = prefer_redis_wait

    def _eval(self, expr: str) -> Any:
        s = SimpleEval()
        s.names = {"state": self.state}
        s.functions = {}
        return s.eval(expr)

    def _eval_bool(self, expr: str) -> bool:
        v = self._eval(expr)
        return bool(v)

    def _append_trace(self, kind: str, node_id: str, detail: Optional[Dict[str, Any]] = None) -> None:
        self.trace.append(
            {
                "ts": datetime.now(timezone.utc).isoformat(),
                "kind": kind,
                "node_id": node_id,
                "detail": detail or {},
            }
        )

    async def run(self, start: Optional[str] = None) -> Dict[str, Any]:
        node_id = start or self.graph.entry
        while node_id:
            self._steps += 1
            if self._steps > self.max_steps:
                raise RuntimeError("Workflow exceeded max_steps (possible infinite loop)")
            node_id = await self._visit(node_id)
        return {"state": self.state, "trace": self.trace}

    async def _visit(self, node_id: str) -> Optional[str]:
        if node_id not in self.graph.nodes:
            raise ValueError(f"Unknown node {node_id!r}")
        spec = self.graph.nodes[node_id]
        ntype = str(spec.get("type", "task"))

        if ntype == "end":
            self._append_trace("end", node_id)
            return None

        if ntype == "task":
            self._append_trace("task", node_id, {"name": spec.get("name")})
            return spec.get("next")

        if ntype == "branch":
            self._append_trace("branch", node_id)
            if self._eval_bool(str(spec["condition"])):
                return spec.get("then")
            return spec.get("else_") or spec.get("else")

        if ntype == "parallel":
            self._append_trace("parallel", node_id)
            arms = spec.get("nodes") or spec.get("arms") or []
            if not arms:
                return spec.get("next")
            await asyncio.gather(*[self._visit_subchain(n) for n in arms])
            return spec.get("next")

        if ntype == "while_loop":
            self._append_trace("while_loop", node_id)
            body = str(spec["body"])
            nxt = spec.get("next")
            max_iter = int(spec.get("max_iterations", 1000))
            for _ in range(max_iter):
                if not self._eval_bool(str(spec["condition"])):
                    break
                await self._visit_chain(body)
            else:
                raise RuntimeError("while_loop exceeded max_iterations")
            return nxt

        if ntype == "foreach":
            self._append_trace("foreach", node_id)
            items_key = str(spec["items_key"])
            var = str(spec.get("var_name", "item"))
            body = str(spec["body"])
            items = self.state.get(items_key)
            if not isinstance(items, list):
                items = []
            for item in items:
                self.state[var] = item
                await self._visit_chain(body)
            return spec.get("next")

        if ntype == "wait_event":
            self._append_trace("wait_event", node_id)
            key = str(spec["event_key"])
            timeout_s = float(spec.get("timeout_seconds", 3600.0))
            ok = await wait_for_external_signal(
                self.tenant_id,
                key,
                timeout_s,
                prefer_redis=self.prefer_redis_wait,
            )
            if ok:
                return spec.get("on_event_next") or spec.get("next")
            return spec.get("on_timeout_next") or spec.get("next")

        if ntype == "retry":
            self._append_trace("retry", node_id)
            inner = str(spec["inner"])
            attempts = int(spec.get("max_attempts", 3))
            backoff = float(spec.get("backoff_seconds", 1.0))

            async def _run_from_inner() -> None:
                n: Optional[str] = inner
                while n:
                    n = await self._visit(n)

            last_exc: Optional[Exception] = None
            for attempt in range(attempts):
                try:
                    await _run_from_inner()
                    last_exc = None
                    break
                except Exception as e:
                    last_exc = e
                    logger.warning(
                        "retry node %s attempt %s/%s: %s", node_id, attempt + 1, attempts, e
                    )
                    if attempt < attempts - 1:
                        await asyncio.sleep(backoff)
            if last_exc:
                raise last_exc
            return spec.get("next")

        if ntype == "sla":
            self._append_trace("sla", node_id)
            inner = str(spec["inner"])
            deadline = float(spec["deadline_seconds"])
            esc = spec.get("escalation_target", "")

            async def _inner() -> None:
                n = await self._visit(inner)
                while n:
                    n = await self._visit(n)

            try:
                await asyncio.wait_for(_inner(), timeout=deadline)
            except asyncio.TimeoutError:
                self._append_trace("sla_breach", node_id, {"escalation": esc})
                if self.on_sla_breach:
                    await self.on_sla_breach(node_id, esc, self.sla_context)
            return spec.get("next")

        if ntype == "code":
            self._append_trace("code", node_id)
            lang = str(spec.get("language", "python_expr"))
            source = str(spec.get("source", "None"))
            assign_to = spec.get("assign_to")
            if lang == "javascript":
                if MiniRacer is None:
                    raise NotImplementedError(
                        "JavaScript nodes require the `mini-racer` package; use language=python_expr or install mini-racer."
                    )
                if len(source) > 12_000:
                    raise RuntimeError("javascript source exceeds max length")
                mr = MiniRacer()
                st = json.dumps(self.state)
                expr = f"(function(){{ var state = {st}; return ({source}); }})()"
                try:
                    result = mr.eval(expr)
                except Exception as e:
                    raise RuntimeError(f"code node {node_id} failed: {e}") from e
                if assign_to:
                    self.state[str(assign_to)] = result
                return spec.get("next")
            try:
                result = simple_eval(source, names={"state": self.state})
            except Exception as e:
                raise RuntimeError(f"code node {node_id} failed: {e}") from e
            if assign_to:
                self.state[str(assign_to)] = result
            return spec.get("next")

        # default: task-like
        self._append_trace("task", node_id, {"type": ntype})
        return spec.get("next")

    async def _visit_chain(self, start: str) -> None:
        n: Optional[str] = start
        while n:
            n = await self._visit(n)

    async def _visit_subchain(self, start: str) -> None:
        """One branch for parallel — runs until no next."""
        await self._visit_chain(start)
