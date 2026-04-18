"""HMAC-SHA256 verification for external outcome webhooks."""

from __future__ import annotations

import hashlib
import hmac
from typing import Optional

from src.config import settings


def verify_webhook_signature(raw_body: bytes, signature_header: Optional[str]) -> bool:
    """
    Expect header: X-OmniFlow-Signature: v1=<hex lowercase sha256 hmac>
    If AGENTS_WEBHOOK_SECRET is unset, verification is skipped (dev only).
    """
    secret = (settings.AGENTS_WEBHOOK_SECRET or "").strip()
    if not secret:
        return True
    if not signature_header or not signature_header.startswith("v1="):
        return False
    sig = signature_header[3:].strip().lower()
    mac = hmac.new(secret.encode("utf-8"), raw_body, hashlib.sha256).hexdigest()
    return hmac.compare_digest(mac, sig)


def sign_webhook_body(raw_body: bytes) -> str:
    secret = (settings.AGENTS_WEBHOOK_SECRET or "").encode("utf-8")
    mac = hmac.new(secret, raw_body, hashlib.sha256).hexdigest()
    return f"v1={mac}"
