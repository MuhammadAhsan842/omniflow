"""Request-scoped context for agent runs (tenant, DB session, correlation) without threading 20 parameters."""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import Any, Dict, Optional

_ctx: ContextVar[Optional[Dict[str, Any]]] = ContextVar("omniflow_agent_ctx", default=None)


def run_context_set(
    *,
    tenant_id: str,
    db: Any,
    correlation_id: str,
    user_id: Optional[str] = None,
) -> Token:
    return _ctx.set(
        {
            "tenant_id": tenant_id,
            "db": db,
            "correlation_id": correlation_id,
            "user_id": user_id,
        }
    )


def run_context_reset(token: Token) -> None:
    _ctx.reset(token)


def run_context_get() -> Dict[str, Any]:
    return dict(_ctx.get() or {})
