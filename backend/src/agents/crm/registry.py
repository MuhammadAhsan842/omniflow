"""Discover and build CRM providers from configuration (hot path: rebuild is cheap)."""

from __future__ import annotations

from typing import List

from src.agents.crm.adapters.hubspot import HubSpotCRM
from src.agents.crm.adapters.noop import NoopCRM
from src.agents.crm.adapters.rest_template import GenericRestCRM
from src.agents.crm.adapters.salesforce import SalesforceCRM
from src.agents.crm.adapters.twenty import TwentyCRM
from src.agents.crm.base import CRMProvider
from src.config import settings


def build_registry() -> List[CRMProvider]:
    out: List[CRMProvider] = []
    if getattr(settings, "SALESFORCE_INSTANCE_URL", "").strip() and getattr(
        settings, "SALESFORCE_ACCESS_TOKEN", ""
    ).strip():
        out.append(SalesforceCRM())
    if getattr(settings, "HUBSPOT_PRIVATE_APP_TOKEN", "").strip():
        out.append(HubSpotCRM())
    if getattr(settings, "CRM_REST_BASE_URL", "").strip() and getattr(
        settings, "CRM_REST_TOKEN", ""
    ).strip():
        out.append(GenericRestCRM())
    if getattr(settings, "TWENTY_SERVER_URL", "").strip() and getattr(settings, "TWENTY_API_KEY", "").strip():
        out.append(TwentyCRM())
    if not out:
        out.append(NoopCRM())
    return out


def list_provider_ids() -> List[str]:
    return [p.provider_id for p in build_registry()]


def attachment_block_for_master_agent() -> str:
    """
    Injected into the master planner (and growth agent) so routing stays dynamic
    as tenants attach different CRM backends.
    """
    lines = []
    for p in build_registry():
        lines.append(p.describe_for_planner())
    return (
        "### Attached CRM systems (dynamic)\n"
        + "\n".join(f"- {ln}" for ln in lines)
        + "\n\n"
        "Master routing rules:\n"
        "- If the goal involves leads, contacts, opportunities, deals, or pipelines, "
        "include growth-agent steps and structured CRM calls to the right `provider` id.\n"
        "- Prefer an early insight step to choose the best CRM when several are attached.\n"
        "- Use operation names: health | query | search_contacts | create_lead "
        "(payload is JSON per provider).\n"
    )


def describe_for_user() -> str:
    return attachment_block_for_master_agent()
