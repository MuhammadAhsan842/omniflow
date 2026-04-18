"""Integration catalog: shape and stability (no external HTTP when CRM probes mocked)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest

from src.integrations.integration_catalog import build_integration_catalog


@pytest.mark.asyncio
async def test_catalog_returns_eight_connectors_and_summary() -> None:
    with patch(
        "src.integrations.integration_catalog.crm_provider_health_rows",
        new=AsyncMock(return_value=[]),
    ):
        with patch(
            "src.integrations.integration_catalog._probe_stripe",
            new=AsyncMock(return_value=(False, "no key", None)),
        ):
            with patch(
                "src.integrations.integration_catalog._probe_bamboohr",
                new=AsyncMock(return_value=(False, "no key", None)),
            ):
                with patch(
                    "src.integrations.integration_catalog._probe_mailchimp",
                    new=AsyncMock(return_value=(False, "no key", None)),
                ):
                    with patch(
                        "src.integrations.integration_catalog._probe_slack_bot",
                        new=AsyncMock(return_value=(False, "", None)),
                    ):
                        data = await build_integration_catalog()

    assert "connectors" in data
    assert "summary" in data
    assert "generated_at" in data
    assert len(data["connectors"]) == 8
    ids = {c["id"] for c in data["connectors"]}
    assert ids == {
        "salesforce",
        "quickbooks",
        "bamboohr",
        "mailchimp",
        "slack",
        "google_ads",
        "docusign",
        "stripe",
    }
    s = data["summary"]
    assert s["total"] == 8
    assert s["connected"] + s["degraded"] + s["off"] == 8
    for c in data["connectors"]:
        assert c["status"] in ("connected", "degraded", "off")
        assert "icon" in c and "name" in c and "category" in c and "detail" in c
