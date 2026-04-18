"""Ridgeline Construction scenario — unit tests (no Docker required)."""

from __future__ import annotations

from src.integrations.ridgeline_construction_scenario import (
    _co_exceeds_threshold,
    _synthetic_field_denial,
)
from src.integrations.techventures_scenario import dollars_to_stripe_cents


def test_ridgeline_co_exceeds_50k_threshold():
    assert _co_exceeds_threshold(180_000.0) is True
    assert _co_exceeds_threshold(50_000.0) is False
    assert _co_exceeds_threshold(49_999.0) is False


def test_pay_app_cents_matches_deal_amount():
    assert dollars_to_stripe_cents(180_000.0) == 18_000_000


def test_synthetic_field_denial_audit():
    d = _synthetic_field_denial()
    assert d.get("status_code") == 403
    assert d.get("simulated_denial") is True
    audit = d.get("audit") or []
    assert len(audit) >= 2
    assert "Tom Field" in audit[0].get("actor", "")
