"""Dispatch structured CRM calls from agent output to the correct provider."""

from __future__ import annotations

import asyncio
from typing import Any, Dict, Tuple

from src.config import settings

from src.agents.crm.adapters.twenty import TwentyCRM, person_intent_for_create_lead
from src.agents.crm.registry import build_registry


def _classify_error(result: Dict[str, Any]) -> Tuple[str, bool]:
    """
    Returns (error_type, retryable).
    """
    status_code = result.get("status_code")
    if isinstance(status_code, int):
        if status_code in {408, 425, 429} or status_code >= 500:
            return "upstream_http_transient", True
        if status_code >= 400:
            return "upstream_http_client", False
    err = str(result.get("error") or "").lower()
    if not err:
        return "unknown", False
    transient_tokens = (
        "timeout",
        "timed out",
        "temporarily unavailable",
        "connection reset",
        "connection refused",
        "network is unreachable",
        "name or service not known",
    )
    if any(t in err for t in transient_tokens):
        return "transport_transient", True
    if "unknown operation" in err or "missing" in err or "required" in err:
        return "configuration_or_input", False
    return "upstream_error", False


async def _call_with_retry(
    provider: Any,
    *,
    provider_id: str,
    operation: str,
    payload: Dict[str, Any],
) -> Dict[str, Any]:
    max_retries = int(max(getattr(settings, "CRM_GATEWAY_RETRIES", 1), 0))
    backoff_ms = int(max(getattr(settings, "CRM_GATEWAY_RETRY_BACKOFF_MS", 200), 0))
    attempts = 0
    last: Dict[str, Any] = {}
    while attempts <= max_retries:
        attempts += 1
        out = await provider.call(operation, payload)
        if not isinstance(out, dict):
            out = {"ok": False, "error": "provider_returned_non_dict"}
        if out.get("ok"):
            out.setdefault("meta", {})
            if isinstance(out["meta"], dict):
                out["meta"]["retry_count"] = attempts - 1
                out["meta"]["error_type"] = None
            return out
        err_type, retryable = _classify_error(out)
        out.setdefault("meta", {})
        if isinstance(out["meta"], dict):
            out["meta"]["retry_count"] = attempts - 1
            out["meta"]["error_type"] = err_type
            out["meta"]["retryable"] = retryable
        last = out
        if not retryable or attempts > max_retries:
            break
        if backoff_ms > 0:
            await asyncio.sleep((backoff_ms / 1000.0) * attempts)

    last.setdefault("provider", provider_id)
    last.setdefault("operation", operation)
    return last


async def dispatch(provider_id: str, operation: str, payload: Dict[str, Any]) -> Dict[str, Any]:
    pid = (provider_id or "").strip().lower()
    registry = build_registry()
    twenty = next((p for p in registry if isinstance(p, TwentyCRM)), None)
    # LLMs often emit provider `rest` while Twenty is the configured CRM; person-shaped create_lead
    # must hit Twenty's /rest/people, not a generic /leads path (avoids company mutations with person fields).
    if (
        operation == "create_lead"
        and pid == "rest"
        and person_intent_for_create_lead(payload)
    ):
        if twenty is not None:
            return await _call_with_retry(
                twenty,
                provider_id=twenty.provider_id,
                operation=operation,
                payload=payload,
            )
    # search_contacts on generic `rest` must not hit CRM_REST `/contacts/search` when Twenty is attached;
    # those calls return non-person payloads; Twenty adapter always resolves people.
    if operation == "search_contacts" and pid == "rest" and twenty is not None:
        return await _call_with_retry(
            twenty,
            provider_id=twenty.provider_id,
            operation=operation,
            payload=payload,
        )
    for p in registry:
        if p.provider_id == pid:
            return await _call_with_retry(
                p,
                provider_id=p.provider_id,
                operation=operation,
                payload=payload,
            )
    for p in registry:
        if pid and pid in p.provider_id:
            return await _call_with_retry(
                p,
                provider_id=p.provider_id,
                operation=operation,
                payload=payload,
            )
    return {
        "ok": False,
        "error": f"unknown CRM provider '{provider_id}'",
        "available": [p.provider_id for p in registry],
        "meta": {"error_type": "unknown_provider", "retryable": False, "retry_count": 0},
    }
