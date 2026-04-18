"""HubSpot CRM adapter (private app token)."""

from __future__ import annotations

import time
from typing import Any, Dict

from src.agents.crm.base import CRMProvider
from src.config import settings

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[misc, assignment]


class HubSpotCRM(CRMProvider):
    provider_id = "hubspot"
    display_name = "HubSpot"

    def __init__(self) -> None:
        self._token = (getattr(settings, "HUBSPOT_PRIVATE_APP_TOKEN", None) or "").strip()

    async def call(self, operation: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        if not self._token:
            return {
                "ok": False,
                "provider": self.provider_id,
                "error": "HUBSPOT_PRIVATE_APP_TOKEN not set",
            }
        if httpx is None:
            return {"ok": False, "provider": self.provider_id, "error": "httpx not installed"}
        base = "https://api.hubapi.com"
        headers = {"Authorization": f"Bearer {self._token}", "Content-Type": "application/json"}
        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=30.0) as client:
                if operation == "health":
                    r = await client.get(f"{base}/crm/v3/objects/contacts?limit=1", headers=headers)
                elif operation == "search_contacts":
                    term = payload.get("term", "")
                    body = {
                        "filterGroups": [
                            {
                                "filters": [
                                    {
                                        "propertyName": "firstname",
                                        "operator": "CONTAINS_TOKEN",
                                        "value": term[:100],
                                    }
                                ]
                            }
                        ],
                        "limit": 20,
                    }
                    r = await client.post(
                        f"{base}/crm/v3/objects/contacts/search",
                        headers=headers,
                        json=body,
                    )
                elif operation == "query":
                    path = payload.get("path", "/crm/v3/objects/contacts")
                    r = await client.get(f"{base}{path}", headers=headers)
                elif operation == "create_lead":
                    props = payload.get("record") or payload.get("properties") or {}
                    r = await client.post(
                        f"{base}/crm/v3/objects/contacts",
                        headers=headers,
                        json={"properties": props},
                    )
                else:
                    return {
                        "ok": False,
                        "provider": self.provider_id,
                        "error": f"unknown operation {operation}",
                    }
            ms = int((time.monotonic() - t0) * 1000)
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
