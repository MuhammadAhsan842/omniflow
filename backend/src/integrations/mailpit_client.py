"""Mailpit: SMTP capture (port 1025) + HTTP API for assertions (port 8025)."""

from __future__ import annotations

import email
import smtplib
import time
from email.message import EmailMessage
from typing import Any, Dict, List, Optional

from src.config import settings

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[misc, assignment]


class MailpitClient:
    def __init__(
        self,
        smtp_host: Optional[str] = None,
        smtp_port: Optional[int] = None,
        http_base: Optional[str] = None,
    ) -> None:
        self.smtp_host = smtp_host or settings.MAILPIT_SMTP_HOST
        self.smtp_port = int(smtp_port or settings.MAILPIT_SMTP_PORT)
        self.http_base = (http_base or settings.MAILPIT_HTTP_BASE or "").rstrip("/")

    def send_smtp(
        self,
        *,
        to_addrs: str,
        subject: str,
        body_text: str,
        from_addr: Optional[str] = None,
    ) -> None:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["To"] = to_addrs
        msg["From"] = from_addr or settings.MAILPIT_FROM_ADDRESS
        msg.set_content(body_text)
        with smtplib.SMTP(self.smtp_host, self.smtp_port, timeout=30) as smtp:
            smtp.send_message(msg)

    async def list_messages(self, limit: int = 50) -> Dict[str, Any]:
        if httpx is None:
            return {"messages": [], "error": "httpx not installed — pip install httpx (needed for Mailpit HTTP API)"}
        if not self.http_base:
            return {"messages": [], "error": "MAILPIT_HTTP_BASE unset (e.g. http://127.0.0.1:8025)"}
        url = f"{self.http_base}/api/v1/messages"
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                r = await client.get(url, params={"limit": limit})
            r.raise_for_status()
            return r.json()
        except Exception as e:
            return {"messages": [], "error": str(e)}

    async def get_message(self, msg_id: str) -> Dict[str, Any]:
        if httpx is None or not self.http_base:
            return {"error": "httpx missing or MAILPIT_HTTP_BASE unset"}
        url = f"{self.http_base}/api/v1/message/{msg_id}"
        try:
            async with httpx.AsyncClient(timeout=20.0) as client:
                r = await client.get(url)
            r.raise_for_status()
            return r.json()
        except Exception as e:
            return {"error": str(e)}

    async def latest_bodies_containing(self, needle: str, max_check: int = 30) -> List[str]:
        """Return plaintext bodies (best-effort) of recent messages containing needle."""
        data = await self.list_messages(limit=max_check)
        out: List[str] = []
        messages = data.get("messages") if isinstance(data, dict) else None
        if not messages:
            return out
        for m in messages:
            mid = m.get("ID") if isinstance(m, dict) else None
            if not mid:
                continue
            full = await self.get_message(str(mid))
            if full.get("error"):
                continue
            text = self._extract_text(full)
            if needle.lower() in text.lower():
                out.append(text)
        return out

    @staticmethod
    def _extract_text(mailpit_msg: Dict[str, Any]) -> str:
        """Mailpit returns Text, HTML, or raw MIME — normalize to searchable string."""
        if not isinstance(mailpit_msg, dict):
            return ""
        if mailpit_msg.get("Text"):
            return str(mailpit_msg["Text"])
        raw = mailpit_msg.get("Raw") or mailpit_msg.get("Source")
        if raw:
            try:
                p = email.message_from_string(raw) if isinstance(raw, str) else email.message_from_bytes(raw)
                if p.is_multipart():
                    for part in p.walk():
                        if part.get_content_type() == "text/plain":
                            return part.get_payload(decode=True).decode("utf-8", errors="replace")
                return p.get_payload(decode=True).decode("utf-8", errors="replace") if p.get_payload() else ""
            except Exception:
                return str(raw)[:8000]
        return str(mailpit_msg)[:8000]

    async def wait_for_text(
        self,
        needle: str,
        *,
        attempts: int = 15,
        delay_s: float = 1.0,
    ) -> bool:
        for _ in range(attempts):
            bodies = await self.latest_bodies_containing(needle, max_check=40)
            if bodies:
                return True
            time.sleep(delay_s)
        return False

    async def any_message_addressed_to(self, email: str, limit: int = 50) -> bool:
        """True if any recent message has To matching this address (Mailpit API shape)."""
        data = await self.list_messages(limit=limit)
        messages = data.get("messages") if isinstance(data, dict) else None
        if not messages:
            return False
        needle = email.strip().lower()
        for m in messages:
            if not isinstance(m, dict):
                continue
            to = m.get("To") or []
            if isinstance(to, list):
                for t in to:
                    if isinstance(t, dict):
                        addr = (t.get("Address") or "").lower()
                        if addr == needle:
                            return True
                    elif isinstance(t, str) and needle in t.lower():
                        return True
            elif isinstance(to, str) and needle in to.lower():
                return True
        return False
