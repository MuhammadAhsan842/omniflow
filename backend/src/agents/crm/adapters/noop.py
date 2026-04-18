"""Fallback CRM when no external system is configured (deterministic stub)."""

from __future__ import annotations

from typing import Any, Dict

from src.agents.crm.base import CRMProvider


class NoopCRM(CRMProvider):
    provider_id = "noop"
    display_name = "Local stub CRM"

    async def call(self, operation: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        return {
            "ok": True,
            "provider": self.provider_id,
            "operation": operation,
            "stub": True,
            "echo": payload,
            "message": "No CRM credentials configured — attach Salesforce, HubSpot, or CRM_REST_*.",
        }
