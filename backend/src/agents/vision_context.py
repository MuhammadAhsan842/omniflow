"""Request-scoped image payload for PureLens Visual Inspector (mirrors context.py).

Keeps the frozen ``run_omniflow_async`` signature unchanged: routes stash a data URL
here before the run; ``domain_runners`` reads it when ``agent == "visual"``.

Uses ContextVar *plus* a process-local nesting stack. asyncio.gather / thread
handoffs in this stack sometimes lose ContextVar copies; the stack keeps the
photo available for the duration of ``set`` → ``reset`` so Visual Inspector
actually receives the upload.
"""

from __future__ import annotations

from contextvars import ContextVar, Token
from typing import List, Optional

_pending_image: ContextVar[Optional[str]] = ContextVar(
    "omniflow_pending_image", default=None
)
_stack: List[Optional[str]] = []


def set_pending_image(image_data_url: Optional[str]) -> Token:
    """Store a data URL (or None) for the current run."""
    _stack.append(image_data_url)
    return _pending_image.set(image_data_url)


def reset_pending_image(token: Token) -> None:
    if _stack:
        _stack.pop()
    _pending_image.reset(token)


def get_pending_image() -> Optional[str]:
    """Return the pending image data URL for this run, if any."""
    val = _pending_image.get()
    if val:
        return val
    if _stack:
        return _stack[-1]
    return None


def clear_pending_image() -> None:
    """Clear without a token (best-effort; prefer reset_pending_image when possible)."""
    _pending_image.set(None)
    _stack.clear()
