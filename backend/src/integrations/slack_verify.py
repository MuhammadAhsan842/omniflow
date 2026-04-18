"""Verify Slack request signatures (Events API, slash commands, interactivity)."""

from __future__ import annotations

import hashlib
import hmac
import time
from typing import Optional


def verify_slack_signature(
    *,
    signing_secret: str,
    body: bytes,
    timestamp_header: Optional[str],
    signature_header: Optional[str],
    max_age_seconds: int = 300,
) -> bool:
    if not signing_secret or not signature_header or not timestamp_header:
        return False
    try:
        ts = int(timestamp_header)
    except ValueError:
        return False
    if abs(time.time() - ts) > max_age_seconds:
        return False
    sig_base = b"v0:" + timestamp_header.encode("ascii") + b":" + body
    my_sig = (
        "v0="
        + hmac.new(signing_secret.encode("utf-8"), sig_base, hashlib.sha256).hexdigest()
    )
    return hmac.compare_digest(my_sig, signature_header)
