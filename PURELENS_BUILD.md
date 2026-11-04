# PureLens Build Memory — Phase 0 findings

**Repo:** `/home/muhammad/Desktop/omniflow`  
**Branch:** `purelens-cursor` (created from `feature/enterprise-ui-redesign` @ `9b578aa`)  
**Scope of this file:** Phase 0 analysis only. No code was changed. Later phases **read this file first** and must not re-explore the repo for orientation.

---

## 0. Central naming decision (needs confirmation — Assumption #1)

The brief’s agent table has **Coordinator + 6 specialists = 7 identities**. Existing OmniFlow treats `insight` as the meta-orchestrator **outside** the usual “secondary pool,” with domain agents in `_SYSTEMS` / `DOMAIN_AGENTS`.

**Proposed PureLens slugs (load-bearing across Phase 1):**

| PureLens role       | Slug         | Real vs rule-based                         |
|---------------------|--------------|--------------------------------------------|
| Coordinator         | `insight`    | LLM orchestrator (identity kept, guide rewritten) |
| Visual Inspector    | `visual`     | Real OpenAI multimodal vision              |
| Geo-Risk Analyst    | `geo`        | Deterministic GPS vs seeded risk corridors |
| Supplier Profiler   | `supplier`   | Deterministic history/doc score            |
| Complaint Analyst   | `complaint`  | Rule-based clustering on seeded complaints|
| Report Writer       | `report`     | LLM dossier from prior steps               |
| Verification Agent  | `verify`     | LLM adversarial review; HIGH/CRITICAL only |

**New `DOMAIN_AGENTS` / `_SYSTEMS` set:**  
`{"visual", "geo", "supplier", "complaint", "report", "verify", "insight"}`  
(replaces `{"talent", "finance", "growth", "market", "insight"}`).

**`_DELEGATABLE` (secondary pool):** the six specialists **excluding** `insight` — matches today’s convention where `_DELEGATABLE` is the parallel-delegation pool and `insight` stays primary coordinator:

`frozenset({"visual", "geo", "supplier", "complaint", "report", "verify"})`

CRM Talent/Finance/Growth/Market **module CRUD stays on disk**; those agent identities are removed from the planner vocabulary only.

---

## 1. Reuse / rename / build map (verified paths + line numbers)

### FROZEN — understand interface; do not modify (except noted surgical edits)

| File | Confirmed interface | Notes |
|------|---------------------|-------|
| `backend/src/agents/omniflow.py` | `DOMAIN_AGENTS` **L44**; `run_omniflow_async` **L502–508**; `resume_omniflow_async` **L643+**; `_state_to_public_dict` **L812+**; HITL pause via `create_human_interrupt` ~**L584–615** / resume ~**L755+** | **ONE allowed edit:** `DOMAIN_AGENTS` set contents only. HITL/audit/tx untouched. |
| `backend/src/agents/planner_engine.py` | `_DELEGATABLE` **L23**; `_PLANNER_BASE` **L242–260**; `get_planner_system_prompt` **L263–264** (appends CRM attachment); `build_plan_dag` **L286**; `run_plan_dag_continue` **L642**; `run_plan_with_replan` **L786**; HITL when `tool=="interrupt"` ~**L742–758** | **ONE allowed surgical edit:** `_PLANNER_BASE` + `_DELEGATABLE` (and as part of that edit, stop appending CRM via `get_planner_system_prompt` — see Assumption #2). No other functions change. |
| `backend/src/agents/persistence.py` | interrupts, checkpoints, embeddings, memory retrieval | Untouched. |
| `backend/src/agents/redis_acp.py` | ACP publish | Untouched. |
| `backend/src/agents/context.py` | `ContextVar` pattern **L8–33** (`run_context_set` / `reset` / `get`) | **Pattern to mirror** for `vision_context.py`; do not repurpose this file for images. |

**HITL mechanics (critical for guardrail design):**  
A run **pauses** when the DAG reaches a step with `tool == "interrupt"` and HITL pause is enabled (`OMNI_HITL_PAUSE_ENABLED` + `allow_hitl_pause`). Guardrails escalate domain step `status` to `needs_review` / `pending_review` and raise `risk` (≥ `AGENT_HIGH_RISK_SCORE`, default **0.72**) — that feeds honesty/headlines and smart-notify, but the **persisted human gate** is the planner’s `interrupt` step. Therefore `_PLANNER_BASE` must require: **HIGH/CRITICAL → staging → interrupt → (verify) → commit**; LOW/MEDIUM skip interrupt.

### REWRITE — change content, keep structure

| File | Symbol / region | Current | PureLens change |
|------|-----------------|---------|-----------------|
| `backend/src/agents/schemas.py` | `PlanStep.agent` Literal **L29** | `talent\|finance\|growth\|market\|insight\|system` | → `visual\|geo\|supplier\|complaint\|report\|verify\|insight\|system` |
| same | `secondary_agents_domain_only` allow-list **L57** | CRM five | → PureLens seven (incl. `insight`) |
| same | `CRMCallSpec` **L10–21**, `crm_calls` **L113–117**, finance/talent/market optional fields **L123–147** | CRM/dollar flavoured | **Leave in place** (unused). Add **`signal_count: Optional[int]`** and **`verdict_tier: Optional[Literal["LOW","MEDIUM","HIGH","CRITICAL"]]`** on `DomainAgentStructuredResponse` (guardrail sets `verdict_tier`; agents may emit `signal_count`). |
| `backend/src/agents/omniflow.py` | `DOMAIN_AGENTS` **L44** | old 5 | → PureLens 7-identity set (§0) |
| `backend/src/agents/domain_runners.py` | Guides **L24–64**; `_SYSTEMS` **L66–71**; `_AGENT_VISIBLE_ROLES` **L106–112**; `crm_extra` **L292–294** | CRM agents | → 7 PureLens guides; visibility map; **delete** CRM attachment injection for growth/insight |
| `backend/src/agents/agent_guardrails.py` | `apply_domain_guardrails` **L57–141** | journal / $ exposure / market outbound / talent fairness | → signal-count → verdict tier; preserve `_escalate_status` **L22–24** and high-risk→`needs_review` floor **L131–139** |
| `backend/src/agents/planner_engine.py` | `_PLANNER_BASE` **L242–260**, `_DELEGATABLE` **L23**, `get_planner_system_prompt` **L263–264** | CRM-aware | → fixed milk-inspection DAG shape; no CRM attachment |

### BUILD — genuinely new

| Area | Plan |
|------|------|
| `backend/src/agents/llm_gateway.py` | Sibling of `_openai_compat_chat_completion_text` **L156**: multimodal `content` with `image_url` data URL. Gate: `_resolve_llm_mode()` **L106** + OpenAI key. Never fabricate vision. Fail soft → honest “vision unavailable”. |
| `backend/src/agents/vision_context.py` | New; mirror `context.py`. `set`/`reset`/`get` pending image data URL. |
| `backend/src/agents/routes.py` | `OmniFlowRunRequest` **L180**; `omniflow_run` calls `run_omniflow_async` **L319**; stream path **L423**. Add `image_data_url` (**data:image/…;base64,… only** — reject `http(s):` SSRF). Set/reset vision context around both call sites. Also lift top-level `verdict_tier` from step results into response (frozen `_state_to_public_dict` must not be edited) — Assumption #8. |
| `backend/src/modules/purelens/{models,service,routes}.py` | Copy `modules/talent/` pattern (`Base, TimestampMixin, TenantMixin`, `String` PK uuid). Models: `Supplier`, `Sample`, `Complaint`, `Verdict`. Permissions like `purelens:samples:view` (RBAC has no fixed catalog; `has_permission` + superuser bypass). |
| `backend/src/main.py` | Mount next to talent/finance routers **L223–226** → e.g. `/api/v1/purelens`. |
| `backend/migrations/versions/003_purelens.py` | `down_revision = "002_phase2_modules"` (`002` **L7–8**). |
| `backend/scripts/seed_purelens_demo.py` | Model on `seed_healthcare_demo.py` (`_resolve_user` **L108**, `main` **L180**). ~15 samples; **hard-wire one CRITICAL (HITL) + one clean LOW**. |
| Frontend | `Sidebar.tsx` `NAV_GROUPS` **L111+**; logo **L257–260**. New `frontend/app/{cases,cases/[id],suppliers,alerts,reports}/`. Reuse `apiClient.omniflowRun` **L409**, `resolveAgentsInterrupt` **L485**, `OmniRunResultView`. Drop TalentFlow/FinanceFlow/GrowthFlow/MarketFlow from nav. Rebrand user-visible OmniFlow → PureLens (login **L132/235**, `layout.tsx` title **L18**, sidebar). |

---

## 2. Golden-path reuse chain (engine unchanged)

```
Case detail → photo + Run inspection
  → apiClient.omniflowRun(goal, thread_id, image_data_url)
  → POST /api/v1/agents/run  (routes.py sets vision_context)
  → run_omniflow_async(...)     [FROZEN]
      → run_plan_with_replan → build_plan_dag   [prompt rewrite only]
      → parallel waves → run_domain_agent(...)
          → visual reads vision_context → real vision or honest degrade
          → apply_domain_guardrails → verdict_tier + risk/status
      → interrupt tool on HIGH/CRITICAL → create_human_interrupt
  → resolveAgentsInterrupt → resume_omniflow_async  [FROZEN]
  → report/verify → audit trail in response
```

---

## 3. Phase touch-lists (exact files/symbols)

### Phase 1 — Costume + script (no new infra)
1. `schemas.py` — `PlanStep.agent`, `secondary_agents` allow-list, add `signal_count` + `verdict_tier`.
2. `omniflow.py` — **only** `DOMAIN_AGENTS` L44.
3. `domain_runners.py` — guides, `_SYSTEMS`, `_AGENT_VISIBLE_ROLES`, remove `crm_extra` CRM injection.
4. `agent_guardrails.py` — replace CRM/dollar rules with signal→tier; keep escalate + high-risk floor.
5. `planner_engine.py` — `_PLANNER_BASE`, `_DELEGATABLE`, `get_planner_system_prompt` without CRM attachment.
6. **TEST:** `curl` `/api/v1/agents/run` — six specialists run; CRITICAL fires HITL; approve+resume → dossier; 3× determinism on hard-wired goals. **STOP.**

### Phase 2 — Vision
1. `llm_gateway.py` — multimodal completion helper.
2. New `vision_context.py`.
3. `routes.py` — validate `image_data_url`; wrap `run_omniflow_async`; top-level `verdict_tier`.
4. `domain_runners.py` — `visual` branch.
5. **TEST:** two photos → different visual commentary / tier shift; CRITICAL+photo still gates. **STOP.**

### Phase 3 — Data + seed
1. `modules/purelens/*` + `main.py` mount.
2. Migration `003_purelens.py`; run locally.
3. `seed_purelens_demo.py` with deterministic CRITICAL + LOW samples.
4. **TEST:** list endpoints; hard-wired cases show expected tiers. **STOP.**

### Phase 4 — Frontend reskin
1. Sidebar + login + layout rebrand; nav = Dashboard / Cases / Suppliers / Alerts / Reports; remove old Flow entries.
2. Build pages wired to PureLens endpoints; case detail = upload → run → agents → tier → HITL → dossier + audit.
3. **TEST:** full golden path; empty/loading/populated/error states polished. **STOP.**

---

## 4. Guardrail tier proposal (Assumption #6)

| Tier     | Signal rule (draft) | Status/risk effect |
|----------|---------------------|--------------------|
| LOW      | 0–1 signals         | `success`; risk low |
| MEDIUM   | 2 signals           | `success` or light review; risk mid |
| HIGH     | 3 signals           | `needs_review`; risk ≥ HITL floor; planner must include `interrupt` |
| CRITICAL | 4+ **or** any single “confirmed adulterant” / hard-seed flag | `needs_review`/`pending_review`; risk high; `interrupt` required |

`verdict_tier` is set **only** in `apply_domain_guardrails` (agents instructed not to invent it). Geo/supplier/complaint specialists contribute deterministic `signal_count` / metrics; visual contributes LLM cues that guardrails normalize.

**Demo control (seed):**  
- Sample **CLEAN**: geo corridor clean + supplier score high + no complaints + visual optional → forced LOW via seed metadata the rule agents read.  
- Sample **GATE**: geo in risk corridor + bad supplier score + complaint cluster → CRITICAL even if vision fails/degrades.

---

## 5. Assumptions needing confirmation (numbered)

1. **Agent slugs** in §0 (`visual/geo/supplier/complaint/report/verify` + `insight`) — confirm or rename now.
2. **CRM removal:** strip usage from planner prompt + domain guides + `get_planner_system_prompt` / `crm_extra`; leave `backend/src/agents/crm/*` on disk. Confirm (vs physical delete).
3. **Vision plumbing:** contextvar (not new param on frozen `run_omniflow_async`). Confirm.
4. **Tenant:** seed reuses existing tenant/user via `_resolve_user()` (Mauritius regulator conceptually). Confirm.
5. **Legacy nav:** remove TalentFlow/FinanceFlow/GrowthFlow/MarketFlow from PureLens sidebar; backends stay. Confirm.
6. **Tier thresholds** in §4 — confirm or supply exact buckets.
7. **Photo storage:** sample photos as base64/`Text` (or URL-less demo upload only at run time) — no S3 for demo. Confirm.
8. **`verdict_tier` on API response:** lift in `routes.py` (not frozen `omniflow.py`). Confirm.
9. **Honesty UI:** no fabricated accuracy %, “validated”, “trained ML”, or lab-confirmation rates anywhere in PureLens surfaces. Roadmap items labelled “Roadmap / Phase 2” only. Confirm this is the display rule for Phase 4.
10. **Prior worktree:** `/home/muhammad/Desktop/omniflow-purelens` has experimental PureLens edits. This build proceeds **only** on `~/Desktop/omniflow` @ `purelens-cursor` and does **not** copy that worktree unless you say to. Confirm.

---

## 6. Out of scope / follow-ups file

Mid-phase discoveries go to `PURELENS_FOLLOWUPS.md` (create when first needed) — do not silently expand phase scope.

Known non-goals for demo golden path:
- Deleting CRM package
- Refactoring frozen orchestrator / persistence / ACP
- Real RASFF / spectral libraries / lab calibration (Roadmap placeholders only)
- Kafka/Redis perfection if agents already run with OpenAI locally

---

## 7. Phase 0 gate

**Status:** Phase 0–4 implemented on `purelens-cursor` (resumed 2026-08-07).

Smoke verified:
- `MU-MLK-GATE` → CRITICAL + HITL interrupt → approve resume
- `MU-MLK-CLEAN` → LOW, no interrupt
- Frontend `/cases` 200

Demo: http://127.0.0.1:3000/login (`admin@omniflow.dev` / `password123`) → Cases.
