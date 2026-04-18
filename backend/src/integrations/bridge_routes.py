"""
Slack slash commands + Teams-style approval callbacks → HITL resume.

Slack: configure Request URL to POST /api/v1/integrations/slack/commands
Teams / automation: POST /api/v1/integrations/teams/approval with Bearer token.
"""

from __future__ import annotations

import asyncio
import hmac
import logging
import urllib.parse
import time
from typing import Any, Dict, Optional

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy import text
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from src.agents.omniflow import resume_omniflow_async
from src.config import settings
from src.db.session import get_db, engine
from src.integrations.extras_routes import crm_provider_health_rows
from src.integrations.integration_catalog import build_integration_catalog
from src.integrations.slack_verify import verify_slack_signature

logger = logging.getLogger(__name__)

router = APIRouter()


def _parse_slack_form(body: bytes) -> Dict[str, str]:
    parsed = urllib.parse.parse_qs(body.decode("utf-8"))
    return {k: v[0] if v else "" for k, v in parsed.items()}


class TeamsApprovalBody(BaseModel):
    interrupt_id: str = Field(..., min_length=8, max_length=40)
    approved: bool
    note: str | None = Field(None, max_length=4000)
    tenant_id: str = Field(
        default="",
        description="Target tenant (required if bridge token is shared across tenants).",
    )


def _verify_bridge_bearer(authorization: str | None, expected: str) -> bool:
    if not expected or not authorization:
        return False
    if authorization.startswith("Bearer "):
        return hmac.compare_digest(authorization[7:].strip(), expected.strip())
    return False


@router.post("/slack/commands")
async def slack_slash_command(
    request: Request,
    db: AsyncSession = Depends(get_db),
) -> Dict[str, Any]:
    """
    Slash command body: `approve <interrupt_id>` | `reject <interrupt_id> [note]`
    Uses SLACK_SIGNING_SECRET; resolves interrupt for SLACK_DEFAULT_TENANT_ID.
    """
    body = await request.body()
    secret = (getattr(settings, "SLACK_SIGNING_SECRET", None) or "").strip()
    if not secret:
        raise HTTPException(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="SLACK_SIGNING_SECRET not configured",
        )
    ok = verify_slack_signature(
        signing_secret=secret,
        body=body,
        timestamp_header=request.headers.get("x-slack-request-timestamp"),
        signature_header=request.headers.get("x-slack-signature"),
    )
    if not ok:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid Slack signature")

    form = _parse_slack_form(body)
    raw = (form.get("text", "") or "").strip()

    tenant_id = getattr(settings, "SLACK_DEFAULT_TENANT_ID", None) or settings.AGENTS_DEV_TENANT_ID

    parts = raw.split(None, 2)
    if len(parts) < 2 or parts[0].lower() not in ("approve", "reject"):
        return {
            "response_type": "ephemeral",
            "text": "Usage: `/omniflow approve <interrupt_id>` or `/omniflow reject <interrupt_id> [note]`",
        }

    action = parts[0].lower()
    interrupt_id = parts[1]
    note = parts[2] if len(parts) > 2 else None
    approved = action == "approve"

    try:
        result = await resume_omniflow_async(
            interrupt_id,
            approved,
            db=db,
            tenant_id=tenant_id,
            user_id="slack-bridge",
            resolution_note=note,
        )
    except Exception as e:
        logger.exception("Slack bridge resume failed")
        return {"response_type": "ephemeral", "text": f"Error: {e}"[:2000]}

    status_txt = "approved" if approved else "rejected"
    done = result.get("done") if isinstance(result, dict) else None
    return {
        "response_type": "in_channel",
        "text": f"Interrupt `{interrupt_id}` {status_txt}. done={done}",
    }


@router.post("/teams/approval")
async def teams_approval_callback(
    body: TeamsApprovalBody,
    db: AsyncSession = Depends(get_db),
    authorization: Optional[str] = Header(None),
) -> Dict[str, Any]:
    """
    Power Automate / Logic Apps can POST JSON here with static Bearer INTEGRATIONS_BRIDGE_TOKEN.
    """
    token = (getattr(settings, "INTEGRATIONS_BRIDGE_TOKEN", None) or "").strip()
    if not token or not _verify_bridge_bearer(authorization, token):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing bearer token")

    tenant_id = body.tenant_id.strip() or settings.AGENTS_DEV_TENANT_ID
    result = await resume_omniflow_async(
        body.interrupt_id,
        body.approved,
        db=db,
        tenant_id=tenant_id,
        user_id="teams-bridge",
        resolution_note=body.note,
    )
    return {"ok": True, "result": result}


async def _db_reachable() -> tuple[bool, float | None]:
    t0 = time.perf_counter()
    try:
        async with asyncio.timeout(2.5):
            async with engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
        ms = (time.perf_counter() - t0) * 1000
        return True, round(ms, 2)
    except Exception:
        return False, None


@router.get("/health")
async def integrations_health() -> Dict[str, Any]:
    """Operator checks: DB reachability + bridge configuration flags (no secrets)."""
    ok, ms = await _db_reachable()
    crm = await crm_provider_health_rows()
    return {
        "database_reachable": ok,
        "database_latency_ms": ms,
        "slack_commands_configured": bool((getattr(settings, "SLACK_SIGNING_SECRET", None) or "").strip()),
        "teams_bridge_configured": bool((getattr(settings, "INTEGRATIONS_BRIDGE_TOKEN", None) or "").strip()),
        "crm_providers": crm,
    }


@router.get("/catalog")
async def integrations_catalog() -> Dict[str, Any]:
    """
    Dynamic enterprise connector catalog (Salesforce, QBO, BambooHR, Mailchimp, Slack, Google Ads, DocuSign, Stripe).
    Combines env configuration with live HTTP probes where credentials exist. No secrets in the payload.
    """
    return await build_integration_catalog()


@router.get("/capabilities")
async def bridge_capabilities() -> Dict[str, Any]:
    """Public: which bridge features are configured (no secrets)."""
    return {
        "slack_commands": {
            "configured": bool((getattr(settings, "SLACK_SIGNING_SECRET", None) or "").strip()),
            "endpoint": "POST /api/v1/integrations/slack/commands",
            "default_tenant": getattr(settings, "SLACK_DEFAULT_TENANT_ID", None)
            or settings.AGENTS_DEV_TENANT_ID,
        },
        "teams_approval": {
            "configured": bool((getattr(settings, "INTEGRATIONS_BRIDGE_TOKEN", None) or "").strip()),
            "endpoint": "POST /api/v1/integrations/teams/approval",
            "auth": "Authorization: Bearer <INTEGRATIONS_BRIDGE_TOKEN>",
        },
    }
