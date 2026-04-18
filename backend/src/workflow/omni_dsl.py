"""Validated JSON graph DSL for Omni control-flow workflows."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, model_validator


NodeType = Literal[
    "task",
    "branch",
    "parallel",
    "while_loop",
    "foreach",
    "wait_event",
    "retry",
    "sla",
    "code",
    "end",
]


class WorkflowGraph(BaseModel):
    """
    Directed graph of nodes. `entry` is the start node id.

    Node payloads are stored as dicts; `type` discriminates behavior (see omni_executor).
    """

    entry: str
    nodes: Dict[str, Dict[str, Any]] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _entry_exists(self) -> WorkflowGraph:
        if self.entry not in self.nodes:
            raise ValueError(f"entry node {self.entry!r} not in nodes")
        return self

    def node_type(self, node_id: str) -> str:
        raw = self.nodes[node_id].get("type", "task")
        return str(raw)


class CopilotDraftRequest(BaseModel):
    """Plain-English process description for AI workflow drafting."""

    description: str = Field(..., min_length=3, max_length=16000)


class NLQueryRequest(BaseModel):
    """Natural language query — answered by structured stub or future NL→SQL."""

    query: str = Field(..., min_length=1, max_length=4000)


class MeetingNotesRequest(BaseModel):
    """Paste notes/transcript → action items (LLM when available)."""

    text: str = Field(..., min_length=10, max_length=64000)


class SummarizeRequest(BaseModel):
    """Summarize run / audit / record."""

    subject_type: Literal["workflow_run", "audit_trail", "record"] = "workflow_run"
    subject_id: Optional[str] = None
    raw_text: Optional[str] = None


class AnomalyScanRequest(BaseModel):
    """Trigger anomaly heuristics on Omni workflow + HITL metrics (scope is informational)."""

    scope: Literal["expense", "approvals", "vendor_payments", "all"] = "all"
    window_days: int = 30
