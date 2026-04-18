"""Pluggable CRM layer — attach Salesforce, HubSpot, or any REST CRM."""

from src.agents.crm.gateway import dispatch
from src.agents.crm.registry import attachment_block_for_master_agent, build_registry, list_provider_ids

__all__ = [
    "attachment_block_for_master_agent",
    "build_registry",
    "dispatch",
    "list_provider_ids",
]
