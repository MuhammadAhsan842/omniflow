"""Salesforce CRM adapter (REST + optional SOQL)."""

from __future__ import annotations

import time
from typing import Any, Dict

from src.agents.crm.base import CRMProvider
from src.config import settings

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[misc, assignment]


class SalesforceCRM(CRMProvider):
    provider_id = "salesforce"
    display_name = "Salesforce"

    def __init__(self) -> None:
        self._instance_url = (getattr(settings, "SALESFORCE_INSTANCE_URL", None) or "").rstrip("/")
        self._token = (getattr(settings, "SALESFORCE_ACCESS_TOKEN", None) or "").strip()

    async def call(self, operation: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self._token or not self._instance_url:
            return {
                "ok": False,
                "provider": self.provider_id,
                "error": "missing SALESFORCE_INSTANCE_URL or SALESFORCE_ACCESS_TOKEN",
            }
        if httpx is None:
            return {"ok": False, "provider": self.provider_id, "error": "httpx not installed"}

        headers = {
            "Authorization": f"Bearer {self._token}",
            "Content-Type": "application/json",
        }
        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                if operation == "health":
                    r = await client.get(
                        f"{self._instance_url}/services/data/v59.0/limits",
                        headers=headers,
                    )
                elif operation == "query":
                    q = payload.get("q") or payload.get("soql") or "SELECT Id FROM User LIMIT 1"
                    from urllib.parse import quote

                    r = await client.get(
                        f"{self._instance_url}/services/data/v59.0/query/?q={quote(q)}",
                        headers=headers,
                    )
                elif operation == "search_contacts":
                    term = payload.get("term", "")
                    q = (
                        f"SELECT Id, Name, Email FROM Contact WHERE Name LIKE '%{term[:80]}%' LIMIT 20"
                    )
                    from urllib.parse import quote

                    r = await client.get(
                        f"{self._instance_url}/services/data/v59.0/query/?q={quote(q)}",
                        headers=headers,
                    )
                elif operation == "create_lead":
                    body = payload.get("record") or payload
                    r = await client.post(
                        f"{self._instance_url}/services/data/v59.0/sobjects/Lead/",
                        headers=headers,
                        json=body,
                    )
                else:
                    return {
                        "ok": False,
                        "provider": self.provider_id,
                        "error": f"unknown operation {operation}",
                    }
            ms = int((time.monotonic() - t0) * 1000)
            data: Any
            try:
                data = r.json()
            except Exception:
                data = {"raw": r.text[:2000]}
            return {
                "ok": r.status_code < 400,
                "provider": self.provider_id,
                "status_code": r.status_code,
                "duration_ms": ms,
                "data": data,
            }
        except Exception as e:
            return {"ok": False, "provider": self.provider_id, "error": str(e)}
