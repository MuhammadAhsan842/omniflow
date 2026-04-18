"""Twenty CRM adapter: person vs company routing for create_lead / search_contacts."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.agents.crm import gateway as crm_gateway
from src.agents.crm.adapters.twenty import TwentyCRM
from src.auth.rbac import match_permission


@pytest.mark.asyncio
async def test_create_lead_routes_to_person_when_contact_fields() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.create_person = AsyncMock(return_value={"ok": True, "data": {}})
        inst.create_company = AsyncMock(return_value={"ok": True})
        await crm.call(
            "create_lead",
            {"firstName": "Sarah", "lastName": "Chen", "email": "sarah@example.com"},
        )
        inst.create_person.assert_awaited_once()
        inst.create_company.assert_not_called()


@pytest.mark.asyncio
async def test_create_lead_routes_to_company_when_no_contact_fields() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.create_person = AsyncMock(return_value={"ok": True})
        inst.create_company = AsyncMock(return_value={"ok": True, "data": {}})
        await crm.call("create_lead", {"name": "Acme Corp", "domainName": "acme.com"})
        inst.create_company.assert_awaited_once()
        inst.create_person.assert_not_called()


@pytest.mark.asyncio
async def test_search_contacts_defaults_to_list_people() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.list_people = AsyncMock(return_value={"ok": True, "data": {}})
        await crm.call("search_contacts", {})
        inst.list_people.assert_awaited_once()


@pytest.mark.asyncio
async def test_search_contacts_respects_explicit_people_path() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.request = AsyncMock(return_value={"ok": True, "data": {}})
        inst.list_people = AsyncMock(return_value={"ok": True})
        await crm.call(
            "search_contacts",
            {"path": "/rest/people?filter=foo", "method": "GET"},
        )
        inst.request.assert_awaited()
        inst.list_people.assert_not_called()


def test_rbac_global_wildcard_matches_workflow_permission() -> None:
    assert match_permission("*:*:*", "workflow:trigger:create") is True


@pytest.mark.asyncio
async def test_create_lead_given_name_routes_to_person() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.create_person = AsyncMock(return_value={"ok": True, "data": {}})
        inst.create_company = AsyncMock(return_value={"ok": True})
        await crm.call(
            "create_lead",
            {"givenName": "Sarah", "familyName": "Chen", "work_email": "sarah@example.com"},
        )
        inst.create_person.assert_awaited_once()
        inst.create_company.assert_not_called()


@pytest.mark.asyncio
async def test_create_lead_nested_person_routes_to_person() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.create_person = AsyncMock(return_value={"ok": True, "data": {}})
        inst.create_company = AsyncMock(return_value={"ok": True})
        await crm.call(
            "create_lead",
            {"person": {"firstName": "James", "lastName": "Okafor", "email": "j@example.com"}},
        )
        inst.create_person.assert_awaited_once()
        inst.create_company.assert_not_called()


@pytest.mark.asyncio
async def test_search_contacts_companies_path_uses_people() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.list_people = AsyncMock(return_value={"ok": True, "data": {"people": []}})
        inst.request = AsyncMock(return_value={"ok": True})
        await crm.call("search_contacts", {"path": "/rest/companies", "method": "GET"})
        inst.list_people.assert_awaited_once()
        inst.request.assert_not_called()


@pytest.mark.asyncio
async def test_create_lead_human_name_without_email_routes_to_person() -> None:
    """Regression: LLM-only full name must not hit POST /rest/companies (Twenty rejects person fields)."""
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.create_person = AsyncMock(return_value={"ok": True, "data": {}})
        inst.create_company = AsyncMock(return_value={"ok": True})
        await crm.call("create_lead", {"name": "Sarah Chen"})
        inst.create_person.assert_awaited_once()
        inst.create_company.assert_not_called()


@pytest.mark.asyncio
async def test_dispatch_rest_person_create_lead_routes_to_twenty_when_registered() -> None:
    tw = TwentyCRM()
    with patch.object(tw, "call", new_callable=AsyncMock) as m_call:
        with patch.object(crm_gateway, "build_registry", return_value=[tw]):
            await crm_gateway.dispatch(
                "rest",
                "create_lead",
                {"firstName": "James", "lastName": "Okafor", "email": "j@example.com"},
            )
    m_call.assert_awaited_once()


@pytest.mark.asyncio
async def test_dispatch_rest_search_contacts_routes_to_twenty_when_registered() -> None:
    tw = TwentyCRM()
    with patch.object(tw, "call", new_callable=AsyncMock) as m_call:
        with patch.object(crm_gateway, "build_registry", return_value=[tw]):
            await crm_gateway.dispatch("rest", "search_contacts", {"path": "/rest/companies"})
    m_call.assert_awaited_once()
    args = m_call.await_args
    assert args[0][0] == "search_contacts"


@pytest.mark.asyncio
async def test_search_contacts_graphql_path_uses_list_people() -> None:
    crm = TwentyCRM()
    with patch("src.agents.crm.adapters.twenty.TwentyRestClient") as m:
        inst = m.return_value
        inst.configured.return_value = True
        inst.list_people = AsyncMock(return_value={"ok": True, "data": []})
        inst.request = AsyncMock(return_value={"ok": True})
        await crm.call("search_contacts", {"path": "/graphql", "method": "POST"})
        inst.list_people.assert_awaited_once()
        inst.request.assert_not_called()
