"""
Product vs implementation map for OmniFlow agentic / platform features.

Used by GET /api/v1/agents/roadmap. Update statuses as features ship.
Statuses: implemented | partial | planned
"""

from __future__ import annotations

from typing import Any, Dict, List, TypedDict


class CapabilityItem(TypedDict, total=False):
    id: str
    name: str
    status: str
    notes: str


def _cat(
    category_id: str,
    title: str,
    items: List[CapabilityItem],
) -> Dict[str, Any]:
    return {"id": category_id, "title": title, "items": items}


def get_product_capability_matrix() -> Dict[str, Any]:
    """Structured roadmap for dashboards and external tooling."""
    categories: List[Dict[str, Any]] = [
        _cat(
            "orchestration",
            "AI Agent Orchestration Layer",
            [
                {
                    "id": "multi_agent",
                    "name": "Multi-agent delegation (HR, Finance, Sales, Marketing domains)",
                    "status": "implemented",
                    "notes": "PlanStep.secondary_agents: parallel asyncio.gather on executor/checker steps + merged step result (delegation + per-agent memory rows). Domain guardrails + CRM/tools per agent.",
                },
                {
                    "id": "goal_dag",
                    "name": "Goal decomposition into dependency-aware task graph",
                    "status": "implemented",
                    "notes": "PlanDAG + topological waves in planner_engine.",
                },
                {
                    "id": "replan",
                    "name": "Auto-replanning on step failure",
                    "status": "implemented",
                    "notes": "run_plan_with_replan; OMNI_PLAN_MAX_PASSES.",
                },
                {
                    "id": "memory",
                    "name": "Agent memory per organization",
                    "status": "implemented",
                    "notes": "agent_decision_memory embeddings on run complete; retrieve_recent_thread_memory (per-thread) + semantic recall (per-agent; tenant-wide for insight/growth). Delegated steps store one embedding per specialist.",
                },
                {
                    "id": "hitl",
                    "name": "Human-in-the-loop interrupt points + decision cards",
                    "status": "implemented",
                    "notes": "Persisted gates: DAG pauses at `interrupt` when OMNI_HITL_PAUSE_ENABLED; GET /interrupts/pending; POST /interrupts/{id}/resolve resumes.",
                },
            ],
        ),
        _cat(
            "tutorials_alignment",
            "Patterns from reference tutorials (mapped to OmniFlow)",
            [
                {
                    "id": "dataops_pet",
                    "name": "DataOps: plan → code/exec → LLM tester (self-verify)",
                    "status": "partial",
                    "notes": "POST /api/v1/agents/dataops/self-verify (simpleeval + LLM verify); POST /api/v1/agents/dataops/pandas-sandbox — AST-hardened subprocess transform(df).",
                },
                {
                    "id": "langgraph_hitl",
                    "name": "LangGraph interrupt + approve + execute",
                    "status": "implemented",
                    "notes": "POST /api/v1/agents/langgraph/hitl/start + .../hitl/resume (MemorySaver, interrupt_before human_gate); run-demo remains for smoke.",
                },
                {
                    "id": "hierarchical_open",
                    "name": "Hierarchical planner → executor → aggregator",
                    "status": "partial",
                    "notes": "Planner + per-step domain agents; aggregator-style final narrative TBD.",
                },
            ],
        ),
        _cat(
            "command_center",
            "Command Center / Executive Intelligence",
            [
                {
                    "id": "health_score",
                    "name": "Operational health score",
                    "status": "partial",
                    "notes": "GET /api/v1/executive/command-center health_score (0–100) from failures, SLA, HITL backlog; also GET /api/v1/dashboard/kpis.",
                },
                {
                    "id": "kanban_gantt",
                    "name": "Cross-functional Kanban + Gantt",
                    "status": "partial",
                    "notes": "Frontend /planning (Kanban + Gantt) + GET /api/v1/executive/kanban-board & /gantt/tasks; capacity GET /api/v1/process-intelligence/capacity/snapshot.",
                },
                {
                    "id": "heatmap",
                    "name": "Bottleneck heatmap",
                    "status": "partial",
                    "notes": "command-center bottleneck_hint from avg trace depth; dedicated heatmap UI TBD.",
                },
                {
                    "id": "decision_inbox",
                    "name": "Decision inbox",
                    "status": "implemented",
                    "notes": "GET /api/v1/executive/decision-inbox (pending HITL); resolve via POST /api/v1/agents/interrupts/{id}/resolve.",
                },
                {
                    "id": "okr",
                    "name": "Rolling OKR tracker",
                    "status": "partial",
                    "notes": "CRUD GET/POST/PATCH /api/v1/executive/okrs (OmniOKR); UI rollups TBD.",
                },
                {
                    "id": "predictive",
                    "name": "Predictive alerts",
                    "status": "partial",
                    "notes": "GET /api/v1/executive/predictive-forecast (linear baseline) + POST /api/v1/analytics/ml/* (feature store ingest, sklearn train/predict: logistic/Ridge).",
                },
            ],
        ),
        _cat(
            "integrations",
            "Deep Integration Ecosystem",
            [
                {"id": "connectors", "name": "Native connectors (BambooHR, QBO, SFDC, …)", "status": "partial", "notes": "CRM/registry + adapters; breadth limited."},
                {"id": "webhooks", "name": "Universal webhook engine", "status": "partial", "notes": "Signed webhooks for outcomes; general engine TBD."},
                {
                    "id": "bisync",
                    "name": "Bi-directional sync",
                    "status": "partial",
                    "notes": "OmniSyncJob queue + background sync_worker executes Integration.sync_data(); pass api_key in job payload or env defaults.",
                },
                {
                    "id": "integration_health",
                    "name": "Integration health monitor",
                    "status": "partial",
                    "notes": "GET /api/v1/integrations/health — DB, Slack/Teams flags, CRM provider health calls (build_registry).",
                },
                {
                    "id": "field_mapping",
                    "name": "No-code field mapping",
                    "status": "partial",
                    "notes": "CRUD /api/v1/integrations/field-mappings (rules_json per entity).",
                },
            ],
        ),
        _cat(
            "workflow_engine",
            "Workflow Engine (branching, SLA, versioning)",
            [
                {"id": "branching", "name": "Branching, loops, parallel, wait-for-event", "status": "implemented", "notes": "Omni control-flow (omni_executor); wait_event uses Redis LPUSH/BRPOP when OMNI_WAIT_EVENT_REDIS + healthy Redis, else in-memory. POST /api/v1/omni/events/signal."},
                {"id": "sla", "name": "SLA timers and escalation", "status": "implemented", "notes": "sla nodes + asyncio timeout; OmniSLAEvent + Kafka omni.workflow.sla_breached when producer up."},
                {"id": "versioning", "name": "Versioning and rollback", "status": "implemented", "notes": "Immutable versions per slug; POST .../rollback/{version}."},
                {
                    "id": "code_node",
                    "name": "Code escape hatch in workflow nodes",
                    "status": "partial",
                    "notes": "python_expr via simpleeval; javascript via V8 isolate (mini-racer) with `state` injected — install mini-racer.",
                },
            ],
        ),
        _cat(
            "communication",
            "Unified Communication Layer",
            [
                {"id": "comments", "name": "In-context comments", "status": "implemented", "notes": "POST /api/v1/omni/comments; threads by context_type/id."},
                {
                    "id": "smart_notifications",
                    "name": "Smart notifications",
                    "status": "implemented",
                    "notes": "OmniInAppNotification on OmniFlow complete (risk/needs_review urgency), HITL required (critical), run failure (high), gate rejected; OmniNotificationPref min_urgency floor filters delivery.",
                },
                {
                    "id": "mentions",
                    "name": "@mentions with context",
                    "status": "implemented",
                    "notes": "In-app inbox + POST /omni/comments schedules email (SMTP/Mailpit) + optional Twilio SMS + push webhook; GET/PUT /api/v1/executive/delivery-prefs per user.",
                },
                {
                    "id": "slack_bridge",
                    "name": "Slack / Teams approval bridge",
                    "status": "partial",
                    "notes": "Slack slash (signed) + Teams HTTP approve/reject resume workflow; full chat sync and org mapping remain roadmap.",
                },
            ],
        ),
        _cat(
            "data_records",
            "Unified Data & Records Layer",
            [
                {"id": "entity_linking", "name": "Cross-system entity linking", "status": "implemented", "notes": "POST /api/v1/omni/data/entity-links."},
                {
                    "id": "doc_store",
                    "name": "Smart document store",
                    "status": "partial",
                    "notes": "OmniCustomRecord record_kind=document + content_preview; /api/v1/omni/data/custom-records.",
                },
                {
                    "id": "custom_objects",
                    "name": "Custom object builder",
                    "status": "partial",
                    "notes": "Same API with record_kind=custom_object + payload_json.",
                },
                {
                    "id": "global_search",
                    "name": "Global search",
                    "status": "partial",
                    "notes": "GET /api/v1/omni/data/search — SQL ilike across definitions, runs, comments, entity links; OpenSearch/pg_trgm for scale.",
                },
                {"id": "lineage", "name": "Data lineage viewer", "status": "implemented", "notes": "OmniLineageEdge + GET /lineage/{id}."},
            ],
        ),
        _cat(
            "copilot",
            "AI Copilot (embedded)",
            [
                {"id": "workflow_draft", "name": "Workflow drafting from natural language", "status": "implemented", "notes": "POST /api/v1/omni/copilot/draft-workflow (llm_gateway chat_completion)."},
                {
                    "id": "anomaly",
                    "name": "Anomaly detection",
                    "status": "partial",
                    "notes": "POST /api/v1/omni/copilot/anomaly-scan — heuristic flags from workflow failures, SLA events, HITL backlog; external time-series TBD.",
                },
                {"id": "meeting_to_tasks", "name": "Meeting-to-workflow", "status": "implemented", "notes": "POST /copilot/meeting-notes."},
                {"id": "summarize", "name": "Summarization of runs / audit", "status": "implemented", "notes": "POST /copilot/summarize."},
                {
                    "id": "nl_query",
                    "name": "Natural language → structured DB queries",
                    "status": "implemented",
                    "notes": "Allowlisted tables/columns + tenant scope; POST /api/v1/agents/query/nl and POST /api/v1/omni/copilot/nl-query. Not arbitrary SQL.",
                },
            ],
        ),
        _cat(
            "analytics",
            "Analytics & Reporting",
            [
                {
                    "id": "report_builder",
                    "name": "BI report definitions (CRUD + schema)",
                    "status": "partial",
                    "notes": "/api/v1/analytics/bi/reports + GET .../export (csv|json) from process snapshot; builder UI TBD.",
                },
                {
                    "id": "scheduled",
                    "name": "Scheduled reports",
                    "status": "partial",
                    "notes": "Persisted schedules + worker + OmniReportDispatchLog; recipients may include https webhook URLs (POST push); email TBD.",
                },
                {"id": "kpi_dashboards", "name": "Cross-system KPI dashboards", "status": "partial", "notes": "Module dashboards exist; unified KPI layer TBD."},
                {
                    "id": "benchmark",
                    "name": "Benchmark comparisons",
                    "status": "partial",
                    "notes": "GET /api/v1/analytics/benchmark/compare — two process windows + failure/SLA deltas.",
                },
                {
                    "id": "export",
                    "name": "Export Excel / Sheets",
                    "status": "partial",
                    "notes": "OAuth vault: POST /analytics/oauth/google/append-sheet; POST /analytics/oauth/microsoft/table-rows-add + PATCH .../microsoft/range-values (Graph). Encrypt tokens in production.",
                },
            ],
        ),
        _cat(
            "process_intel",
            "Process Intelligence",
            [
                {
                    "id": "process_mining",
                    "name": "Process mining aggregates (DB-backed)",
                    "status": "implemented",
                    "notes": "GET /api/v1/process-intelligence/overview and /mining/export from omni_workflow_runs, human_interrupts, omni_sla_events, definitions.",
                },
                {
                    "id": "roi",
                    "name": "ROI calculator per workflow",
                    "status": "partial",
                    "notes": "Heuristic roi_estimate on GET /api/v1/process-intelligence/overview; calibrate with mining baselines.",
                },
                {
                    "id": "simulation",
                    "name": "Workflow simulation",
                    "status": "partial",
                    "notes": "GET /api/v1/process-intelligence/simulation/preview (heuristic); trace replay worker planned.",
                },
                {
                    "id": "capacity",
                    "name": "Capacity planning",
                    "status": "partial",
                    "notes": "GET /api/v1/process-intelligence/capacity/snapshot — backlog + SLA heuristics.",
                },
                {
                    "id": "handoff",
                    "name": "Handoff scoring",
                    "status": "partial",
                    "notes": "GET /api/v1/process-intelligence/handoff/scores — resolved vs pending interrupt counts; latency when stage timestamps exist.",
                },
                {
                    "id": "process_discovery",
                    "name": "Process discovery (trace edges)",
                    "status": "partial",
                    "notes": "GET /api/v1/process-intelligence/discovery/edges — frequent step transitions from trace_json.",
                },
            ],
        ),
    ]

    summary = {"implemented": 0, "partial": 0, "planned": 0}
    for cat in categories:
        for it in cat["items"]:
            st = it.get("status", "planned")
            if st in summary:
                summary[st] += 1

    return {
        "product": "OmniFlow",
        "summary_counts": summary,
        "categories": categories,
        "engineering_notes": (
            "Unified operator surface: GET /api/v1/system/status (fast) and ?deep=1 for DB/Redis probes; "
            "GET /api/v1/system/capabilities mirrors GET /api/v1/agents/roadmap. "
            "Executive: command-center, decision-inbox, kanban-board, OKR CRUD under /api/v1/executive. "
            "Core agent path: llm_gateway + planner_engine (goal → DAG → parallel waves → replan) + agent_guardrails on domain outputs. "
            "Omni platform: /api/v1/omni workflows + /data/custom-records (documents/custom objects). "
            "Integrations: Slack/Teams bridges, field-mappings, sync-jobs, GET /health (DB + CRM probes). "
            "NL data access: allowlisted structured queries only (POST /api/v1/agents/query/nl), not raw SQL. "
            "Analytics: BI CRUD, CSV/JSON export, benchmark/compare, schedule worker + dispatch logs, export/connectors catalog. "
            "Process intelligence: overview, mining export, discovery/edges, simulation/capacity/handoff. "
            "Workflow code nodes: python_expr (simpleeval) or javascript (mini-racer V8). "
            "DataOps: POST /api/v1/agents/dataops/self-verify + /dataops/pandas-sandbox; LangGraph: run-demo + /langgraph/hitl/start|resume. "
            "ML: /api/v1/analytics/ml/features/ingest, /models/train, /models/predict. "
            "Planning UI: frontend /planning; OAuth Sheets/Excel: /api/v1/analytics/oauth/*; sync_worker + schedule webhooks. "
            "LLM backends: OpenAI-compatible HTTP, Ollama, offline stub."
        ),
    }
