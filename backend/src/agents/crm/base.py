"""Abstract CRM provider — attach any backend by implementing call()."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any, Dict, List


class CRMProvider(ABC):
    """One CRM system (Salesforce, HubSpot, REST template, …)."""

    provider_id: str
    display_name: str

    @abstractmethod
    async def call(self, operation: str, payload: Dict[str, Any]) -> Dict[str, Any]:
        """Execute a named operation with JSON-safe payload."""

    def operations(self) -> List[str]:
        """Stable operation ids this provider supports."""
        return ["health", "query", "search_contacts", "create_lead"]

    def describe_for_planner(self) -> str:
        ops = ", ".join(self.operations())
        return f"{self.display_name} (`{self.provider_id}`): operations [{ops}]"
