# OmniFlow Agentic Platform — Roadmap & Tutorial Alignment

This document maps **reference tutorial patterns** and the **target product surface** to what exists in the repo today and what ships next.

## How the three tutorials relate to OmniFlow

### 1. Self-verifying DataOps (Planner → Executor → Tester, local HF)

- **Pattern:** Plan JSON → generate pandas code → `exec` → LLM “tester” JSON verdict.
- **Fit:** Complements OmniFlow’s **business DAG** (HR/Finance/Sales/Marketing) as an optional **tabular/data slice**—e.g. analytics prep, spreadsheet transforms, metrics QA.
- **In repo today:** Not wired as a first-class pipeline. **JSON extraction** and **structured LLM** patterns are shared via `llm_gateway.py` (OpenAI-compatible + Ollama).
- **Next:** Add an optional **DataOps sandbox** module (restricted `exec`, quotas) *or* route “data tasks” through **Ollama + pydantic** without raw `exec` in the API process.

### 2. Human-in-the-loop (LangGraph + Streamlit: plan → interrupt → approve → execute)

- **Pattern:** Explicit **approval boundary** before tools run; editable plan; resume with `Command(resume=…)`.
- **Fit:** Same product idea as **interrupt + staging + commit** in OmniFlow’s planner vocabulary.
- **In repo today:** **Interrupt** steps in `planner_engine` (`pending_review`); **no** LangGraph runtime; **no** persisted decision inbox / resume API as a full product.
- **Next:** Persist **pending approvals** + **resume** endpoints + **Decision inbox** UI; optionally compile high-level flows to **LangGraph** later without changing the external contract.

### 3. Hierarchical open-source LLM (Planner → Executor steps → Aggregator)

- **Pattern:** Linear JSON plan; per-step executor (llm/python); final aggregator.
- **Fit:** Closest to **master planner + domain agents**; OmniFlow’s **DAG + parallel waves** is **stricter** (dependencies + parallelism).
- **In repo today:** `build_plan_dag` + `run_plan_dag` + `run_plan_with_replan`; domain execution in `domain_runners.py`. **Aggregator** final narrative is implicit in ACP/messages, not a single dedicated “summarizer” node.
- **Next:** Optional **final aggregation** step (insight agent) as a guaranteed last wave in the DAG.

## Core pipeline (implemented)

```
Goal → LLM emits PlanDAG → topological levels → asyncio.gather per level →
on failure → replan with error context (OMNI_PLAN_MAX_PASSES)
```

LLM backends: **OpenAI-compatible** (`OPENAI_BASE_URL` + `OPENAI_API_KEY`), **Ollama**, **offline stub**.

## API: live capability matrix

`GET /api/v1/agents/roadmap` returns JSON: `implemented` | `partial` | `planned` per feature area. Update `src/agents/capability_matrix.py` as features ship.

## Phased delivery (suggested)

| Phase | Focus |
|-------|--------|
| **A — Harden core** | Interrupt persistence + resume + decision inbox; metrics on run success/fail |
| **B — DataOps slice** | Safe sandboxed code path OR notebook-style tasks behind feature flag |
| **C — Integrations** | One connector “gold path” + webhook + health |
| **D — Command center** | Health score, Kanban view of runs, SLA timers |
| **E — Copilot & analytics** | NL → workflow draft, cross-system KPI, scheduled reports |

## Honest positioning

**World-class** is not a single PR: it is **depth** on orchestration, **trust** on human gates, **reliability** on integrations, and **observability** everywhere. The repo has a **solid orchestration spine**; the roadmap above is the path to the full product list you enumerated.
