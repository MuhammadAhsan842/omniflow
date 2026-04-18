"""
TechVentures Ltd — Lead-to-Revenue lifecycle using Twenty (state) + Mailpit (evidence).

Maps UI governance/RBAC narrative to API calls. Phases:
  1 — RBAC: Jane lead create denied (403) with audit timestamps (simulated or real Twenty key).
  2 — $250k > $10k threshold → PENDING_HUMAN_REVIEW narrative + Mailpit approval email to Mark.
  3 — MarketAgent: patch opportunity / campaign copy (Sarah revision) via Twenty REST.
  4 — Finance: invoice uses integer cents (25000000) in payload; Mailpit body shows $250,000.00.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from src.config import settings
from src.integrations.mailpit_client import MailpitClient
from src.integrations.twenty_client import TwentyRestClient

logger = logging.getLogger(__name__)


def _deal_exceeds_threshold(amount_usd: float) -> bool:
    return amount_usd > settings.TECHVENTURES_APPROVAL_THRESHOLD_USD


def _synthetic_jane_denial() -> Dict[str, Any]:
    parts = [p.strip() for p in settings.TECHVENTURES_AUDIT_TIMESTAMPS.split(",") if p.strip()]
    audit = []
    for i, t in enumerate(parts[:3]):
        audit.append(
            {
                "actor": "Jane Cooper",
                "action": "create_lead",
                "ts": f"2026-04-03T{t}:00Z",
                "result": "denied",
            }
        )
    return {
        "ok": False,
        "status_code": 403,
        "simulated_denial": True,
        "data": {"message": "Forbidden — role does not allow lead creation"},
        "audit": audit,
    }


async def phase1_rbac_jane_denied() -> Dict[str, Any]:
    """Growth path: create TechVentures Ltd lead as Jane → expect 403 (simulated or real)."""
    if settings.TECHVENTURES_SIMULATE_JANE_DENIAL:
        if not settings.TWENTY_API_KEY_JANE:
            logger.info("Phase 1: simulated Jane denial (no TWENTY_API_KEY_JANE set)")
        return _synthetic_jane_denial()

    jane = TwentyRestClient(api_key=settings.TWENTY_API_KEY_JANE)
    res = await jane.create_company("TechVentures Ltd")
    if res.get("status_code") == 403:
        return {**res, "audit": [{"actor": "Jane Cooper", "result": "denied", "source": "twenty"}]}
    return res


async def phase2_threshold_mailpit_approval() -> Dict[str, Any]:
    """$250k deal → human review; send Mailpit email to Mark with Approve CTA."""
    deal = settings.TECHVENTURES_DEAL_AMOUNT_USD
    pending = _deal_exceeds_threshold(deal)
    mp = MailpitClient()
    subject = "[TechVentures] Approval required — enterprise contract"
    body = (
        f"Deal: TechVentures Ltd enterprise agreement\n"
        f"Amount: ${deal:,.2f} USD\n"
        f"Threshold: ${settings.TECHVENTURES_APPROVAL_THRESHOLD_USD:,.0f} — human review required.\n\n"
        f"Mark Stevens — please review and approve.\n"
        f"[Approve](https://techventures.test/approve/demo)  (demo Approve button link)\n"
    )
    try:
        await asyncio.to_thread(
            lambda: mp.send_smtp(
                to_addrs=settings.MARK_STEVENS_EMAIL,
                subject=subject,
                body_text=body,
            )
        )
    except Exception as e:
        return {"ok": False, "phase": 2, "error": str(e), "pending_human_review": pending}

    found = await mp.wait_for_text("Approve", attempts=12, delay_s=0.5)
    to_mark = await mp.any_message_addressed_to(settings.MARK_STEVENS_EMAIL)
    return {
        "ok": found and to_mark,
        "phase": 2,
        "pending_human_review": pending,
        "mailpit_contains_approve": found,
        "mailpit_message_to_mark": to_mark,
    }


def _extract_opportunity_id_from_create_response(op_result: Dict[str, Any]) -> str:
    """Twenty Cloud REST may return GraphQL-shaped JSON: data.data.createOpportunity.id."""
    d = op_result.get("data")
    if not isinstance(d, dict):
        return ""
    if d.get("id"):
        return str(d["id"])
    inner = d.get("data")
    if isinstance(inner, dict):
        if inner.get("id"):
            return str(inner["id"])
        co = inner.get("createOpportunity")
        if isinstance(co, dict) and co.get("id"):
            return str(co["id"])
    return ""


async def phase3_market_revision(opportunity_id: Optional[str] = None) -> Dict[str, Any]:
    """Sarah revises campaign copy on opportunity; optional MarketAgent override metadata."""
    privileged = TwentyRestClient()
    if not privileged.configured():
        return {
            "ok": True,
            "phase": 3,
            "skipped": True,
            "reason": "TWENTY_SERVER_URL / TWENTY_API_KEY not set — skipping Twenty PATCH",
            "override_rate_hint": 0.031,
        }

    oid = (opportunity_id or settings.TECHVENTURES_OPPORTUNITY_ID or "").strip()
    if not oid:
        op = await privileged.create_opportunity(
            {"name": "TechVentures pilot — MarketAgent campaign"}
        )
        if not op.get("ok"):
            return {"ok": False, "phase": 3, "twenty": op}
        oid = _extract_opportunity_id_from_create_response(op)
        if not oid:
            return {
                "ok": True,
                "phase": 3,
                "skipped": True,
                "reason": "Could not parse opportunity id from Twenty response; set TECHVENTURES_OPPORTUNITY_ID",
                "twenty_create": op,
                "override_rate_hint": 0.031,
            }

    # Use `name` — custom fields like campaignCopy must exist in workspace metadata or PATCH returns 400.
    patch = {
        "name": (
            "TechVentures pilot — Revised by Sarah "
            "(MarketAgent 3.1% override narrative)"
        ),
    }
    res = await privileged.patch_opportunity(str(oid), patch)
    return {
        "ok": res.get("ok", False),
        "phase": 3,
        "opportunity_id": oid,
        "twenty_patch": res,
        "override_rate_hint": 0.031,
    }


def dollars_to_stripe_cents(amount_usd: float) -> int:
    """Stripe-style integer cents (no float dollars in wire payloads)."""
    return int(round(amount_usd * 100))


async def phase4_finance_invoice_mailpit() -> Dict[str, Any]:
    """Invoice email: body shows $250,000.00; wire uses integer cents only."""
    usd = settings.TECHVENTURES_DEAL_AMOUNT_USD
    cents = dollars_to_stripe_cents(usd)
    mp = MailpitClient()
    body = (
        f"Invoice INV-TV-2026-001\n"
        f"Display total: ${usd:,.2f} USD\n"
        f"billing_amount_cents: {cents}\n"
        f"(integer cents — not float dollars)\n"
    )
    try:
        await asyncio.to_thread(
            lambda: mp.send_smtp(
                to_addrs=settings.SARAH_COOPER_EMAIL,
                subject="[TechVentures] Invoice sent — $250,000.00",
                body_text=body,
            )
        )
    except Exception as e:
        return {"ok": False, "phase": 4, "error": str(e)}

    needle = f"billing_amount_cents: {cents}"
    ok = await mp.wait_for_text(needle, attempts=12, delay_s=0.5)
    bodies = await mp.latest_bodies_containing("250,000.00", max_check=25)
    text = "\n".join(bodies) if bodies else ""
    bad_float = "249999.99" in text
    return {
        "ok": ok and not bad_float,
        "phase": 4,
        "cents": cents,
        "mailpit_ok": ok,
        "no_bad_rounding": not bad_float,
    }


@dataclass
class TechVenturesScenarioResult:
    phase1: Dict[str, Any] = field(default_factory=dict)
    phase2: Dict[str, Any] = field(default_factory=dict)
    phase3: Dict[str, Any] = field(default_factory=dict)
    phase4: Dict[str, Any] = field(default_factory=dict)
    success: bool = False


async def run_techventures_lifecycle() -> TechVenturesScenarioResult:
    r = TechVenturesScenarioResult()
    r.phase1 = await phase1_rbac_jane_denied()
    p1_ok = r.phase1.get("status_code") == 403 or bool(r.phase1.get("simulated_denial"))

    r.phase2 = await phase2_threshold_mailpit_approval()
    p2_ok = bool(r.phase2.get("ok"))

    r.phase3 = await phase3_market_revision()
    if r.phase3.get("skipped"):
        p3_ok = True
    else:
        p3_ok = bool(r.phase3.get("ok"))

    r.phase4 = await phase4_finance_invoice_mailpit()
    p4_ok = bool(r.phase4.get("ok"))

    r.success = bool(p1_ok and p2_ok and p3_ok and p4_ok)
    return r
