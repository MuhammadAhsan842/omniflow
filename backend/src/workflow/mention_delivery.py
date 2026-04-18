"""Email / SMS / webhook push for @mentions (after in-app OmniInAppNotification)."""

from __future__ import annotations

import base64
import logging
from typing import Any, Dict, List, Optional, Sequence

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from src.auth.models import User
from src.config import settings
from src.db.session import async_session
from src.workflow.omni_models import OmniUserDeliveryPrefs

logger = logging.getLogger(__name__)


async def _get_prefs(session: AsyncSession, tenant_id: str, user_id: str) -> Optional[OmniUserDeliveryPrefs]:
    stmt = select(OmniUserDeliveryPrefs).where(
        OmniUserDeliveryPrefs.tenant_id == tenant_id,
        OmniUserDeliveryPrefs.user_id == user_id,
    )
    return (await session.execute(stmt)).scalar_one_or_none()


async def _send_email(to_email: str, subject: str, body: str) -> None:
    if not settings.MENTION_EMAIL_ENABLED:
        return
    host = (settings.SMTP_HOST or "").strip() or settings.MAILPIT_SMTP_HOST
    port = int(settings.SMTP_PORT or settings.MAILPIT_SMTP_PORT)
    from_addr = (settings.SMTP_FROM or "").strip() or settings.MAILPIT_FROM_ADDRESS
    import smtplib
    from email.message import EmailMessage

    msg = EmailMessage()
    msg["Subject"] = subject
    msg["To"] = to_email
    msg["From"] = from_addr
    msg.set_content(body)
    with smtplib.SMTP(host, port, timeout=30) as smtp:
        if settings.SMTP_USE_TLS:
            smtp.starttls()
        user = (settings.SMTP_USER or "").strip()
        pw = (settings.SMTP_PASSWORD or "").strip()
        if user and pw:
            smtp.login(user, pw)
        smtp.send_message(msg)


async def _send_twilio_sms(to_e164: str, body: str) -> None:
    sid = (settings.TWILIO_ACCOUNT_SID or "").strip()
    token = (settings.TWILIO_AUTH_TOKEN or "").strip()
    from_num = (settings.TWILIO_FROM_NUMBER or "").strip()
    if not sid or not token or not from_num:
        logger.debug("Twilio not configured — skip SMS")
        return
    try:
        import httpx

        url = f"https://api.twilio.com/2010-04-01/Accounts/{sid}/Messages.json"
        auth = base64.b64encode(f"{sid}:{token}".encode()).decode()
        async with httpx.AsyncClient(timeout=20.0) as client:
            r = await client.post(
                url,
                headers={"Authorization": f"Basic {auth}"},
                data={"From": from_num, "To": to_e164, "Body": body[:1400]},
            )
        if r.status_code >= 400:
            logger.warning("Twilio SMS failed: %s", r.text[:300])
    except Exception as e:
        logger.warning("Twilio SMS error: %s", e)


async def _send_push_webhook(url: str, payload: Dict[str, Any]) -> None:
    try:
        import httpx

        async with httpx.AsyncClient(timeout=15.0) as client:
            r = await client.post(url, json=payload)
        if r.status_code >= 400:
            logger.warning("push webhook %s: %s", url[:80], r.status_code)
    except Exception as e:
        logger.warning("push webhook error: %s", e)


async def dispatch_mention_channels(
    *,
    tenant_id: str,
    target_user_id: str,
    subject: str,
    body: str,
    ref: Dict[str, Any],
) -> Dict[str, Any]:
    """Load user + delivery prefs; best-effort email/SMS/push."""
    channels: Dict[str, Any] = {"email": None, "sms": None, "push": None}
    async with async_session() as session:
        user = await session.get(User, target_user_id)
        if not user or str(user.tenant_id) != str(tenant_id):
            return {"ok": False, "error": "user_not_found", "channels": channels}
        prefs = await _get_prefs(session, tenant_id, target_user_id)
        email_ok = prefs is None or prefs.email_mentions_enabled is not False
        if email_ok and user.email:
            try:
                await _send_email(user.email, subject, body)
                channels["email"] = "sent"
            except Exception as e:
                channels["email"] = f"error:{e}"
        if prefs and prefs.sms_e164:
            await _send_twilio_sms(prefs.sms_e164, f"{subject}\n{body[:1200]}")
            channels["sms"] = "attempted" if (settings.TWILIO_ACCOUNT_SID or "").strip() else "skipped_no_twilio"
        if prefs and prefs.push_webhook_url:
            await _send_push_webhook(
                prefs.push_webhook_url,
                {"type": "mention", "subject": subject, "body": body[:4000], "ref": ref},
            )
            channels["push"] = "attempted"
    return {"ok": True, "channels": channels}


async def schedule_mention_deliveries(
    *,
    tenant_id: str,
    author_id: str,
    mention_user_ids: Sequence[str],
    body: str,
    ref: Dict[str, Any],
) -> None:
    """Fire-and-forget helper: call via asyncio.create_task after HTTP handler commits."""
    subject = "You were mentioned in Omni"
    for uid in mention_user_ids:
        if not uid or str(uid) == str(author_id):
            continue
        try:
            await dispatch_mention_channels(
                tenant_id=tenant_id,
                target_user_id=str(uid),
                subject=subject,
                body=(body or "")[:8000],
                ref=ref,
            )
        except Exception:
            logger.exception("mention channel delivery failed user=%s", uid)
