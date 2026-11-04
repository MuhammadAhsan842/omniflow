"""Pydantic v2 contracts for planner DAG, ACP wire payloads, and agent outputs."""

from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field, field_validator, model_validator


class CRMCallSpec(BaseModel):
    """Structured CRM operation emitted by domain agents (executed by CRM gateway)."""

    provider: str = Field(
        ...,
        description="CRM id from registry: salesforce | hubspot | rest | noop",
    )
    operation: str = Field(
        ...,
        description="health | query | search_contacts | create_lead",
    )
    payload: Dict[str, Any] = Field(default_factory=dict)


class PlanStep(BaseModel):
    """One node in the planner dependency DAG."""

    id: str = Field(..., min_length=1, description="Stable step id, e.g. s1")
    description: str = Field(..., min_length=1)
    agent: Literal[
        "visual", "geo", "supplier", "complaint", "report", "verify", "insight", "system"
    ] = Field(
        ...,
        description="Owning PureLens specialist agent or system for gates",
    )
    tool: str = Field(
        default="executor",
        description="Logical tool: planner, executor, checker, critic, staging, interrupt, commit",
    )
    depends_on: List[str] = Field(default_factory=list)
    secondary_agents: List[str] = Field(
        default_factory=list,
        max_length=5,
        description=(
            "For executor/checker: additional domain agents run in parallel with `agent` "
            "(same dependencies), then merged into one step result."
        ),
    )

    @field_validator("id")
    @classmethod
    def id_no_comma(cls, v: str) -> str:
        if "," in v or " " in v:
            raise ValueError("step id must be a single token without spaces")
        return v

    @field_validator("secondary_agents")
    @classmethod
    def secondary_agents_domain_only(cls, v: List[str]) -> List[str]:
        allowed = {"visual", "geo", "supplier", "complaint", "report", "verify", "insight"}
        out: List[str] = []
        for a in v:
            if a not in allowed:
                raise ValueError(f"secondary_agents entry must be a domain agent, got {a!r}")
            if a not in out:
                out.append(a)
        return out[:5]

    @model_validator(mode="after")
    def drop_primary_from_secondaries(self) -> PlanStep:
        if self.agent in self.secondary_agents:
            self.secondary_agents = [a for a in self.secondary_agents if a != self.agent]
        return self


class PlanDAG(BaseModel):
    """LLM-emitted execution graph; steps run in parallel when deps satisfied."""

    steps: List[PlanStep] = Field(..., min_length=1, max_length=24)

    def step_by_id(self) -> Dict[str, PlanStep]:
        return {s.id: s for s in self.steps}


class JournalLine(BaseModel):
    """Double-entry line for FinanceAgent self-verify (debits must equal credits)."""

    account: str = Field(..., min_length=1, max_length=256)
    debit: float = Field(0.0, ge=0.0)
    credit: float = Field(0.0, ge=0.0)


class DomainAgentWebSynthesisResponse(BaseModel):
    """Second pass only: revise draft after DuckDuckGo snippets (no new web or CRM)."""

    thought: str = Field(default="", max_length=8000)
    output: str = Field(..., min_length=1, max_length=16000)
    status: Literal["success", "needs_review", "pending_review", "failed"] = "success"
    risk: float = Field(default=0.05, ge=0.0, le=1.0)
    actions: List[str] = Field(default_factory=list, max_length=32)


class DomainAgentStructuredResponse(BaseModel):
    """Structured output every domain agent must produce (validated + retried on failure)."""

    thought: str = Field(default="", max_length=8000)
    output: str = Field(..., min_length=1, max_length=16000)
    status: Literal["success", "needs_review", "pending_review", "failed"] = "success"
    risk: float = Field(default=0.05, ge=0.0, le=1.0)
    actions: List[str] = Field(default_factory=list, max_length=32)
    metrics: Dict[str, float] = Field(default_factory=dict)
    tool_trace: List[str] = Field(
        default_factory=list,
        description="MCP / integration calls executed (or simulated)",
    )
    crm_calls: List[CRMCallSpec] = Field(
        default_factory=list,
        max_length=16,
        description="CRM operations to run via attached providers (dynamic per tenant config)",
    )
    web_searches: List[str] = Field(
        default_factory=list,
        max_length=5,
        description="Optional DuckDuckGo search queries (up to 5); executed server-side, snippets appended to output",
    )
    monetary_exposure_usd: Optional[float] = Field(
        None,
        ge=0.0,
        description="Largest single commitment or transfer discussed (triggers threshold guardrails).",
    )
    journal_lines: List[JournalLine] = Field(
        default_factory=list,
        max_length=64,
        description="Finance: proposed journal entry; server verifies sum(debits)==sum(credits).",
    )
    proposed_outbound_channels: List[str] = Field(
        default_factory=list,
        max_length=8,
        description="Market: email|slack|mailchimp|sms|ads — any non-empty value forces human review.",
    )
    fairness_notes: str = Field(
        default="",
        max_length=4000,
        description="Talent: how bias was mitigated (skills-only, structured rubric, no protected attributes).",
    )
    side_tasks_completed: List[str] = Field(
        default_factory=list,
        max_length=16,
        description="Growth: parallel checks narrated (e.g. crm_lead_sync, credit_stub, email_template).",
    )
    verdict_tier: Optional[Literal["LOW", "MEDIUM", "HIGH", "CRITICAL"]] = Field(
        None,
        description=(
            "PureLens case-level verdict tier. Set deterministically by "
            "agent_guardrails.py on report/verify steps from aggregated "
            "specialist signal counts — agents must not set this themselves."
        ),
    )

    @field_validator("web_searches", mode="before")
    @classmethod
    def cap_web_queries(cls, v: Any) -> List[str]:
        if not v:
            return []
        if not isinstance(v, list):
            return []
        out: List[str] = []
        for x in v[:5]:
            s = str(x).strip()[:500]
            if s:
                out.append(s)
        return out

    @field_validator("proposed_outbound_channels", mode="before")
    @classmethod
    def norm_outbound(cls, v: Any) -> List[str]:
        if not v:
            return []
        if not isinstance(v, list):
            return []
        out: List[str] = []
        for x in v[:8]:
            s = str(x).strip().lower()[:64]
            if s:
                out.append(s)
        return out


class ACPStreamPayload(BaseModel):
    """
    Redis Streams / JetStream payload contract (JSON on wire).
    Protobuf: encode meta_json + fixed fields into a single proto in production.
    """

    schema_version: int = 1
    msg_id: str
    sender: str
    receiver: str
    msg_type: str
    content: str
    thought: str = ""
    ts: str
    meta: Dict[str, Any] = Field(default_factory=dict)
    correlation_id: str = ""
    thread_id: str = ""
    tenant_id: str = ""


class AgentOutcomeWebhook(BaseModel):
    """External systems POST outcomes 24–72h later, matched by correlation_id."""

    tenant_id: str = Field(..., min_length=1, max_length=64, description="Tenant partition for outcomes")
    correlation_id: str = Field(..., min_length=8, max_length=128)
    agent: str = Field(..., min_length=2, max_length=32)
    correct: bool
    metadata: Dict[str, Any] = Field(default_factory=dict)
