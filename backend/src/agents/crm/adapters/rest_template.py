"""Generic REST CRM — attach any HTTP JSON API (Pipedrive-like, custom stacks)."""

from __future__ import annotations

import time
from typing import Any, Dict

from src.agents.crm.base import CRMProvider
from src.config import settings

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[misc, assignment]


class GenericRestCRM(CRMProvider):
    """Uses CRM_REST_BASE_URL + CRM_REST_TOKEN; operations map to HTTP verbs/paths in payload."""

    provider_id = "rest"
    display_name = "Generic REST CRM"

    def __init__(self) -> None:
        self._base = (getattr(settings, "CRM_REST_BASE_URL", None) or "").rstrip("/")
        self._token = (getattr(settings, "CRM_REST_TOKEN", None) or "").strip()
        self._auth_header = getattr(settings, "CRM_REST_AUTH_HEADER", "Bearer")

    async def call(self, operation: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self._base or not self._token:
            return {
                "ok": False,
                "provider": self.provider_id,
                "error": "CRM_REST_BASE_URL or CRM_REST_TOKEN missing",
            }
        if httpx is None:
            return {"ok": False, "provider": self.provider_id, "error": "httpx not installed"}
        method = (payload.get("method") or "GET").upper()
        path = payload.get("path") or self._path_for_operation(operation)
        url = f"{self._base}{path}"
        headers = {
            "Authorization": f"{self._auth_header} {self._token}".strip(),
            "Accept": "application/json",
            "Content-Type": "application/json",
        }
        body = payload.get("body")
        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=35.0) as client:
                r = await client.request(method, url, headers=headers, json=body)
            ms = int((time.monotonic() - t0) * 1000)
            try:
                data = r.json()
            except Exception:
                data = {"raw": r.text[:4000]}
            return {
                "ok": r.status_code < 400,
                "provider": self.provider_id,
                "status_code": r.status_code,
                "duration_ms": ms,
                "data": data,
            }
        except Exception as e:
            return {"ok": False, "provider": self.provider_id, "error": str(e)}

    def _path_for_operation(self, operation: str) -> str:
        return {
            "health": "/health",
            "query": "/contacts",
            "search_contacts": "/contacts/search",
            "create_lead": "/leads",
        }.get(operation, "/")
