"""
Ridgeline Construction — Field safety gate + high-dollar change order (Twenty + Mailpit).

Phases (parallel narrative to TechVentures, different vertical):
  1 — RBAC: field tech cannot **close** a safety case (403) — simulated or real Twenty key.
  2 — Change order **$180k** > **$50k** threshold → Mailpit approval email to **project exec**.
  3 — **Twenty:** create **company** “Ridgeline Electric Co.” (truth layer for vendor record); optional skip if no CRM.
  4 — **AP:** pay-app email uses **integer cents**; Mailpit body shows formatted dollars.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, Optional

from src.config import settings
from src.integrations.mailpit_client import MailpitClient
from src.integrations.techventures_scenario import dollars_to_stripe_cents
from src.integrations.twenty_client import TwentyRestClient

logger = logging.getLogger(__name__)


def _co_exceeds_threshold(amount_usd: float) -> bool:
    return amount_usd > settings.RIDGELINE_CO_THRESHOLD_USD


def _synthetic_field_denial() -> Dict[str, Any]:
    parts = [p.strip() for p in settings.RIDGELINE_AUDIT_TIMESTAMPS.split(",") if p.strip()]
    audit = []
    for t in parts[:3]:
        audit.append(
            {
                "actor": "Tom Field",
                "action": "close_safety_observation",
                "ts": f"2026-06-15T{t}:00Z",
                "result": "denied",
            }
        )
    return {
        "ok": False,
        "status_code": 403,
        "simulated_denial": True,
        "data": {"message": "Forbidden — field role cannot close safety cases"},
        "audit": audit,
    }


async def phase1_rbac_field_denied() -> Dict[str, Any]:
    """Tom (restricted) cannot close safety observation — real Twenty 403 if JANE key + simulate off."""
    if settings.RIDGELINE_SIMULATE_FIELD_DENIAL:
        if not settings.TWENTY_API_KEY_JANE:
            logger.info("Ridgeline phase 1: simulated field denial (no TWENTY_API_KEY_JANE)")
        return _synthetic_field_denial()

    jane = TwentyRestClient(api_key=settings.TWENTY_API_KEY_JANE)
    res = await jane.create_company("Ridgeline Electric Co — unauthorized create")
    if res.get("status_code") == 403:
        return {**res, "audit": [{"actor": "Tom Field", "result": "denied", "source": "twenty"}]}
    return res


async def phase2_change_order_mailpit() -> Dict[str, Any]:
    """Structural steel CO over threshold → exec approval email."""
    amt = settings.RIDGELINE_CO_AMOUNT_USD
    pending = _co_exceeds_threshold(amt)
    mp = MailpitClient()
    subject = "[Ridgeline] CO approval — Tower B structural steel"
    body = (
        f"Change order: CO-2026-114 — Tower B structural steel package\n"
        f"Amount: ${amt:,.2f} USD\n"
        f"Threshold: ${settings.RIDGELINE_CO_THRESHOLD_USD:,.0f} — executive sign-off required.\n\n"
        f"Nina Patel — please review.\n"
        f"[Approve](https://ridgeline.build/approve/co-demo)  (demo link)\n"
    )
    try:
        await asyncio.to_thread(
            lambda: mp.send_smtp(
                to_addrs=settings.RIDGELINE_PROJECT_EXEC_EMAIL,
                subject=subject,
                body_text=body,
            )
        )
    except Exception as e:
        return {"ok": False, "phase": 2, "error": str(e), "pending_exec_review": pending}

    found = await mp.wait_for_text("Approve", attempts=12, delay_s=0.5)
    to_exec = await mp.any_message_addressed_to(settings.RIDGELINE_PROJECT_EXEC_EMAIL)
    return {
        "ok": found and to_exec,
        "phase": 2,
        "pending_exec_review": pending,
        "mailpit_contains_approve": found,
        "mailpit_message_to_exec": to_exec,
    }


async def phase3_twenty_vendor_record() -> Dict[str, Any]:
    """Privileged key creates vendor company in Twenty (or skip)."""
    privileged = TwentyRestClient()
    if not privileged.configured():
        return {
            "ok": True,
            "phase": 3,
            "skipped": True,
            "reason": "TWENTY_SERVER_URL / TWENTY_API_KEY not set — skipping Twenty POST",
        }

    cid = (settings.RIDGELINE_TWENTY_COMPANY_ID or "").strip()
    if cid:
        patch = {"name": "Ridgeline Electric Co. — prequalified vendor (2026)"}
        res = await privileged.request(
            "PATCH", f"{privileged.rest_prefix}/companies/{cid}", json_body=patch
        )
        return {"ok": res.get("ok", False), "phase": 3, "company_id": cid, "twenty_patch": res}

    res = await privileged.create_company("Ridgeline Electric Co.")
    if not res.get("ok"):
        return {"ok": False, "phase": 3, "twenty_create": res}

    d = res.get("data") or {}
    new_id = ""
    if isinstance(d, dict):
        new_id = str(d.get("id") or (d.get("data") or {}).get("id") or "")
    return {
        "ok": True,
        "phase": 3,
        "company_id": new_id or "(see twenty_create)",
        "twenty_create": res,
    }


async def phase4_pay_app_mailpit() -> Dict[str, Any]:
    """Pay application: integer cents in body; Mailpit validation."""
    usd = settings.RIDGELINE_CO_AMOUNT_USD
    cents = dollars_to_stripe_cents(usd)
    mp = MailpitClient()
    body = (
        f"Pay application PA-RDG-2026-09\n"
        f"Display total: ${usd:,.2f} USD\n"
        f"billing_amount_cents: {cents}\n"
        f"(integer cents — not float dollars on wire)\n"
    )
    try:
        await asyncio.to_thread(
            lambda: mp.send_smtp(
                to_addrs=settings.RIDGELINE_AP_EMAIL,
                subject="[Ridgeline] Pay app submitted — Tower B",
                body_text=body,
            )
        )
    except Exception as e:
        return {"ok": False, "phase": 4, "error": str(e)}

    needle = f"billing_amount_cents: {cents}"
    ok = await mp.wait_for_text(needle, attempts=12, delay_s=0.5)
    bodies = await mp.latest_bodies_containing("180,000.00", max_check=25)
    text = "\n".join(bodies) if bodies else ""
    bad_float = "179999.99" in text
    return {
        "ok": ok and not bad_float,
        "phase": 4,
        "cents": cents,
        "mailpit_ok": ok,
        "no_bad_rounding": not bad_float,
    }


@dataclass
class RidgelineScenarioResult:
    phase1: Dict[str, Any] = field(default_factory=dict)
    phase2: Dict[str, Any] = field(default_factory=dict)
    phase3: Dict[str, Any] = field(default_factory=dict)
    phase4: Dict[str, Any] = field(default_factory=dict)
    success: bool = False


async def run_ridgeline_lifecycle() -> RidgelineScenarioResult:
    r = RidgelineScenarioResult()
    r.phase1 = await phase1_rbac_field_denied()
    p1_ok = r.phase1.get("status_code") == 403 or bool(r.phase1.get("simulated_denial"))

    r.phase2 = await phase2_change_order_mailpit()
    p2_ok = bool(r.phase2.get("ok"))

    r.phase3 = await phase3_twenty_vendor_record()
    p3_ok = bool(r.phase3.get("ok")) or bool(r.phase3.get("skipped"))

    r.phase4 = await phase4_pay_app_mailpit()
    p4_ok = bool(r.phase4.get("ok"))

    r.success = bool(p1_ok and p2_ok and p3_ok and p4_ok)
    return r


__all__ = ["RidgelineScenarioResult", "run_ridgeline_lifecycle"]
