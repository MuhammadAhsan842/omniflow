"""TechVentures + Twenty + Mailpit — unit tests (no Docker required)."""

from __future__ import annotations

from src.integrations.techventures_scenario import (
    _deal_exceeds_threshold,
    _extract_opportunity_id_from_create_response,
    _synthetic_jane_denial,
    dollars_to_stripe_cents,
)


def test_stripe_cents_integer_no_float_dollar_wire():
    assert dollars_to_stripe_cents(250_000.0) == 25_000_000
    assert dollars_to_stripe_cents(10.0) == 1000


def test_deal_exceeds_10k_threshold():
    assert _deal_exceeds_threshold(250_000.0) is True
    assert _deal_exceeds_threshold(5_000.0) is False


def test_extract_opportunity_id_graphql_envelope():
    sample = {
        "ok": True,
        "data": {
            "data": {
                "createOpportunity": {"id": "0b2f6d36-e7f2-46c1-bc0c-53186aeefb59"},
            }
        },
    }
    assert _extract_opportunity_id_from_create_response(sample) == "0b2f6d36-e7f2-46c1-bc0c-53186aeefb59"


def test_synthetic_jane_denial_audit_timestamps():
    d = _synthetic_jane_denial()
    assert d.get("status_code") == 403
    assert d.get("simulated_denial") is True
    audit = d.get("audit") or []
    assert len(audit) >= 2
    assert "13:30" in audit[0].get("ts", "")
    assert "13:31" in audit[1].get("ts", "")

