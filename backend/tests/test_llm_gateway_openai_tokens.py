"""Unit tests for OpenAI Chat Completions token parameter selection (gpt-5 vs gpt-4o)."""

from __future__ import annotations

import pytest

from src.agents.llm_gateway import (
    _openai_apply_chat_output_token_limit,
    _openai_model_requires_max_completion_tokens,
)


@pytest.mark.parametrize(
    "model_id, wants_mct",
    [
        ("gpt-5.4-nano", True),
        ("gpt-5-nano-2025-01-01", True),
        ("gpt-4o-mini", False),
        ("gpt-4.1", False),
        ("o1", True),
        ("o1-preview", True),
        ("o4-mini", True),
        ("", False),
    ],
)
def test_openai_model_requires_max_completion_tokens(model_id: str, wants_mct: bool) -> None:
    assert _openai_model_requires_max_completion_tokens(model_id) is wants_mct


def test_openai_apply_chat_output_token_limit_sets_single_key() -> None:
    body: dict = {"model": "x", "messages": []}
    _openai_apply_chat_output_token_limit(body, "gpt-4o-mini", 512)
    assert body.get("max_tokens") == 512
    assert "max_completion_tokens" not in body

    body2: dict = {"model": "y", "messages": []}
    _openai_apply_chat_output_token_limit(body2, "gpt-5.4-nano", 256)
    assert body2.get("max_completion_tokens") == 256
    assert "max_tokens" not in body2
