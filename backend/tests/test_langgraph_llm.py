"""Tests for LangGraph ↔ LLM gateway wiring (mocked — no real API keys needed)."""

from __future__ import annotations

from unittest.mock import AsyncMock, patch

import pytest


# ── LangGraph Runner ──────────────────────────────────────────────────────────


def test_runner_plan_node_calls_llm():
    """Plan node should send a system+user prompt and store the LLM response."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = "1. Research the topic\n2. Draft outline\n3. Write content"
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="ollama"):
            from src.agents.langgraph_runner import _node_plan

            result = _node_plan({"message": "Write a blog post about AI"})

    assert result["step"] == "planned"
    assert "Research the topic" in result["plan"]
    assert result["llm_backend"] == "ollama"
    mock_chat.assert_called_once()
    call_msgs = mock_chat.call_args[0][0]
    assert call_msgs[0]["role"] == "system"
    assert call_msgs[1]["role"] == "user"
    assert "blog post about AI" in call_msgs[1]["content"]


def test_runner_exec_node_calls_llm():
    """Execute node should send plan context and store execution result."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = "Step 1 done: gathered sources. Step 2 done: outlined."
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="openai"):
            from src.agents.langgraph_runner import _node_exec

            result = _node_exec({
                "message": "Write a blog post",
                "plan": "1. Research\n2. Outline",
                "output": "plan_generated",
            })

    assert result["step"] == "executed"
    assert "gathered sources" in result["execution_result"]
    assert result["llm_backend"] == "openai"


def test_runner_verify_node_calls_llm():
    """Verify node should check execution results and produce a verdict."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = "Verdict: PASS\nAll steps completed successfully."
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="groq"):
            from src.agents.langgraph_runner import _node_verify

            result = _node_verify({
                "message": "Write a blog post",
                "plan": "1. Research\n2. Outline",
                "execution_result": "Done: researched and outlined.",
                "output": "plan_generated|executed",
            })

    assert result["step"] == "verified"
    assert "PASS" in result["verification"]
    assert result["llm_backend"] == "groq"


def test_runner_fallback_on_llm_failure():
    """Nodes should gracefully fall back to offline stubs when LLM fails."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.side_effect = ConnectionError("Ollama unreachable")
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="ollama"):
            from src.agents.langgraph_runner import _node_plan

            result = _node_plan({"message": "test goal"})

    assert result["step"] == "planned"
    assert "[offline]" in result["plan"]
    assert result["llm_backend"] == "offline"


def test_runner_full_graph_integration():
    """Full graph should chain plan → execute → verify with LLM calls."""
    responses = iter([
        "1. Step A\n2. Step B",
        "Executed step A and B successfully.",
        "Verdict: PASS. All good.",
    ])
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.side_effect = lambda msgs, **kw: next(responses)
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="anthropic"):
            from src.agents.langgraph_runner import run_langgraph_demo

            result = run_langgraph_demo("Build a dashboard")

    assert result["runtime"] == "langgraph"
    assert result["llm_backend"] == "anthropic"
    state = result["state"]
    assert state["step"] == "verified"
    assert "Step A" in state["plan"]
    assert "successfully" in state["execution_result"]
    assert "PASS" in state["verification"]
    assert mock_chat.call_count == 3


# ── LangGraph HITL ────────────────────────────────────────────────────────────


def test_hitl_plan_node_calls_llm():
    """HITL plan node should generate a plan via LLM."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = "1. Analyze requirements\n2. Design schema\n3. Implement"
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="ollama"):
            from src.agents.langgraph_hitl import _node_plan

            result = _node_plan({"goal": "Redesign the database"})

    assert result["step"] == "planned"
    assert "Analyze requirements" in result["plan"]
    assert result["llm_backend"] == "ollama"


def test_hitl_execute_node_approved():
    """HITL execute node should call LLM when plan is approved."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.return_value = "Database redesigned: new schema deployed."
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="openai"):
            from src.agents.langgraph_hitl import _node_execute

            result = _node_execute({
                "goal": "Redesign the database",
                "plan": "1. Analyze\n2. Design\n3. Implement",
                "human_decision": "approve",
                "outcome": "gate:approve",
            })

    assert result["step"] == "executed"
    assert "redesigned" in result["execution_result"]
    mock_chat.assert_called_once()


def test_hitl_execute_node_rejected():
    """HITL execute node should NOT call LLM when plan is rejected."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        from src.agents.langgraph_hitl import _node_execute

        result = _node_execute({
            "human_decision": "reject",
            "outcome": "gate:reject",
        })

    assert result["step"] == "aborted"
    assert "rejected" in result["execution_result"]
    mock_chat.assert_not_called()


def test_langgraph_hitl_imports_without_langgraph_types_command():
    """Regression: langgraph 0.0.x has no ``langgraph.types.Command`` (ModuleNotFoundError)."""
    import importlib

    import src.agents.langgraph_hitl as lg

    importlib.reload(lg)
    assert lg.MemorySaver is not None


def test_hitl_plan_fallback_on_llm_failure():
    """HITL plan node should fall back gracefully when LLM is unreachable."""
    with patch("src.agents.llm_gateway.chat_completion", new_callable=AsyncMock) as mock_chat:
        mock_chat.side_effect = TimeoutError("LLM timeout")
        with patch("src.agents.llm_gateway.get_resolved_llm_backend", return_value="ollama"):
            from src.agents.langgraph_hitl import _node_plan

            result = _node_plan({"goal": "Some task"})

    assert result["step"] == "planned"
    assert "[offline]" in result["plan"]
    assert result["llm_backend"] == "offline"
