"""Twenty CRM REST client (Bearer API key). Paths follow workspace Core API under /rest/."""

from __future__ import annotations

import time
from typing import Any, Dict, Optional

from src.config import settings

try:
    import httpx
except ImportError:
    httpx = None  # type: ignore[misc, assignment]


class TwentyRestClient:
    """Thin async wrapper; object names match Twenty Core REST (e.g. companies, opportunities)."""

    def __init__(
        self,
        base_url: Optional[str] = None,
        api_key: Optional[str] = None,
        *,
        rest_prefix: Optional[str] = None,
    ) -> None:
        self.base_url = (base_url or settings.TWENTY_SERVER_URL or "").rstrip("/")
        self.api_key = (api_key or settings.TWENTY_API_KEY or "").strip()
        self.rest_prefix = (rest_prefix or settings.TWENTY_REST_PREFIX or "/rest").rstrip("/") or "/rest"

    def configured(self) -> bool:
        return bool(self.base_url and self.api_key)

    def _headers(self) -> Dict[str, str]:
        return {
            "Authorization": f"Bearer {self.api_key}",
            "Accept": "application/json",
            "Content-Type": "application/json",
        }

    async def request(
        self,
        method: str,
        path: str,
        *,
        json_body: Any = None,
        timeout: float = 35.0,
    ) -> Dict[str, Any]:
        if httpx is None:
            return {"ok": False, "error": "httpx not installed"}
        if not self.configured():
            return {"ok": False, "error": "TwentyRestClient: TWENTY_SERVER_URL or api_key missing"}
        url = f"{self.base_url}{path if path.startswith('/') else '/' + path}"
        t0 = time.monotonic()
        try:
            async with httpx.AsyncClient(timeout=timeout) as client:
                r = await client.request(method.upper(), url, headers=self._headers(), json=json_body)
            ms = int((time.monotonic() - t0) * 1000)
            try:
                data = r.json()
            except Exception:
                data = {"raw": r.text[:8000]}
            return {
                "ok": r.status_code < 400,
                "status_code": r.status_code,
                "duration_ms": ms,
                "data": data,
            }
        except Exception as e:
            return {"ok": False, "error": str(e), "duration_ms": int((time.monotonic() - t0) * 1000)}

    async def healthz(self) -> Dict[str, Any]:
        if not self.base_url:
            return {"ok": False, "error": "no base url"}
        if httpx is None:
            return {"ok": False, "error": "httpx not installed"}
        try:
            async with httpx.AsyncClient(timeout=10.0) as client:
                r = await client.get(f"{self.base_url}/healthz")
            return {"ok": r.status_code < 400, "status_code": r.status_code}
        except Exception as e:
            return {"ok": False, "error": str(e)}

    async def create_company(self, name: str, extra: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        body: Dict[str, Any] = {"name": name}
        if extra:
            body.update(extra)
        return await self.request("POST", f"{self.rest_prefix}/companies", json_body=body)

    async def create_person(self, body: Dict[str, Any]) -> Dict[str, Any]:
        """POST /rest/people — firstName, lastName, email, jobTitle, companyId, etc. (Twenty Core REST)."""
        return await self.request("POST", f"{self.rest_prefix}/people", json_body=body)

    async def list_people(self) -> Dict[str, Any]:
        """GET /rest/people — full list / first page (workspace may paginate in `data`)."""
        return await self.request("GET", f"{self.rest_prefix}/people")

    async def create_opportunity(self, payload: Dict[str, Any]) -> Dict[str, Any]:
        """POST body is workspace-specific; include `name`, `amount`, `companyId`, custom fields, etc."""
        return await self.request("POST", f"{self.rest_prefix}/opportunities", json_body=payload)

    async def patch_opportunity(self, opportunity_id: str, patch: Dict[str, Any]) -> Dict[str, Any]:
        return await self.request(
            "PATCH",
            f"{self.rest_prefix}/opportunities/{opportunity_id}",
            json_body=patch,
        )
