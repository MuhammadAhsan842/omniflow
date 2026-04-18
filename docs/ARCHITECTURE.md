# OmniFlow Architecture Deep Dive

## System Architecture Overview

### 5-Layer Architecture

```
┌────────────────────────────────────────────────────┐
│ UI LAYER                                           │
│ - React/Next.js components                         │
│ - Design system (Navy/Sora/Mono)                   │
│ - Real-time updates via WebSocket                  │
└────────────────────────────────────────────────────┘
                        ↓
┌────────────────────────────────────────────────────┐
│ API & ORCHESTRATION LAYER                          │
│ - FastAPI REST/WebSocket APIs (Python)             │
│ - Temporal Python SDK (workflow orchestration)     │
│ - RBAC middleware & auth guards                    │
│ - Request validation & error handling              │
└────────────────────────────────────────────────────┘
                        ↓
┌────────────────────────────────────────────────────┐
│ AI AGENT LAYER (LangGraph)                         │
│ - Agent state machines                             │
│ - Tool executors (module APIs, integrations)       │
│ - Reasoning chains & explainability                │
│ - Approval gates & guardrails                      │
│ - Autonomy level enforcement                       │
└────────────────────────────────────────────────────┘
                        ↓
┌────────────────────────────────────────────────────┐
│ INTEGRATION LAYER                                  │
│ - Unified connector interface                      │
│ - BambooHR, QuickBooks, Salesforce, Stripe, etc.  │
│ - Sync orchestration (real-time + scheduled)      │
│ - Error handling & retry logic                     │
└────────────────────────────────────────────────────┘
                        ↓
┌────────────────────────────────────────────────────┐
│ DATA LAYER                                         │
│ - PostgreSQL (multi-tenant, schema-per-tenant)    │
│ - Redis (sessions, cache, pub/sub)                │
│ - Kafka (event bus, audit trail)                  │
│ - S3/GCS (file storage)                           │
└────────────────────────────────────────────────────┘
```

## Detailed Component Design

### 1. Authentication & Authorization

#### JWT + SAML + TOTP Flow

```
┌─────────────┐
│   User      │
└──────┬──────┘
       │ SAML/Username+Password
       ↓
┌─────────────────────────────┐
│  SAML Identity Provider     │
│  or Local Auth Service      │
└──────────┬──────────────────┘
           │ SAML Response / Credentials
           ↓
┌─────────────────────────────┐
│  MFA/TOTP Verification      │
│  (if enabled)               │
└──────────┬──────────────────┘
           │ TOTP verified
           ↓
┌─────────────────────────────┐
│  JWT Issuer                 │
│  - Access Token (15m)       │
│  - Refresh Token (7d)       │
│  - Embedded: role, tenant   │
└──────────┬──────────────────┘
           │ Tokens
           ↓
┌─────────────────────────────┐
│  Client Storage             │
│  (httpOnly cookies)         │
└─────────────────────────────┘
```

#### RBAC Permission Model

```
User → Role → Permissions → Module Access

Example Mapping:
┌─────────────────────────────────────────┐
│ HR Director                             │
├─────────────────────────────────────────┤
│ ✓ View TalentFlow (full)                │
│ ✓ Create jobs, manage candidates        │
│ ✓ Trigger TalentAgent actions           │
│ ✓ Approve hires ($10K+)                 │
│ ✓ View limited Finance reports          │
│ ✗ Cannot modify Finance rules           │
│ ✗ Cannot access MarketFlow              │
└─────────────────────────────────────────┘

Permission String Format:
"module:resource:action"
Examples:
  - talent:candidates:create
  - talent:candidates:review
  - finance:invoices:approve
  - workflow:triggers:execute
```

### 2. LangGraph AI Agent Architecture

#### Agent Structure

```python
# Pseudocode
from langgraph.graph import StateGraph, START, END

class AgentState:
    """Shared state for all agent operations"""
    user_id: str
    tenant_id: str
    action: str                 # What to do
    context: dict              # Action parameters
    approved: bool = False      # Approval status
    reasoning: list[str] = []  # Reasoning chain
    result: dict = {}          # Outcome
    errors: list[str] = []     # Error log

# Each agent has this structure:
# 1. INTAKE → Parse user action, validate inputs
# 2. REASONING → Decide next steps, check guardrails
# 3. TOOL_USE → Call appropriate tools/APIs
# 4. APPROVAL_CHECK → Evaluate if human review needed
# 5. EXECUTION → Perform the action
# 6. RESULT → Return outcome with explanation
```

#### TalentAgent Example

```
Input: Screen candidate for Senior Engineer role
       └─ Resume analysis, culture fit, technical score
       
INTAKE:
  - Candidate ID: john_doe_123
  - Position: Senior Engineer
  - Current stage: Initial screen
  
REASONING:
  - "Checking candidate qualifications against job requirements"
  - "Analyzing resume for relevant experience (15 years required, has 12)"
  - "Culture fit score: 8.2/10 based on LinkedIn profile"
  - "Technical assessment needed? Yes (data structures weak area)"
  
GUARDRAILS CHECK:
  - Autonomy level: MEDIUM
  - Can proceed? YES (no threshold exceeded)
  - Requires approval? NO (autonomy allows)
  
TOOL_USE:
  - Call: job_requirement_matcher(candidate, position)
  - Call: resume_analyzer(resume_pdf)
  - Call: linkedin_enricher(candidate_url)
  
EXECUTION:
  - Update candidate status → "Technical Assessment Pending"
  - Schedule assessment with HR team
  - Notify candidate of next steps
  
RESULT:
  {
    "decision": "PROCEED_WITH_ASSESSMENT",
    "confidence": 0.92,
    "reasoning_chain": ["Meets 8/10 job requirements", "Strong culture fit"],
    "next_step": "Technical assessment scheduled for March 10",
    "explainability": "Medium autonomy allowed unilateral scheduling. Score exceeded 0.85 threshold."
  }
```

#### LangGraph Graph Structure

```
        ┌─────────────┐
        │   START     │
        └──────┬──────┘
               │
        ┌──────▼──────────┐
        │ INTAKE NODE     │
        │ - Validate      │
        │ - Parse inputs  │
        └──────┬──────────┘
               │
        ┌──────▼──────────────────┐
        │ REASONING NODE          │
        │ - Analyze state         │
        │ - Generate reasoning    │
        │ - Check guardrails      │
        └──────┬─────────────────┬┘
               │                 │
            Need               No need
           approval?            approval?
               │                 │
        ┌──────▼────────┐   ┌────▼─────────────┐
        │ APPROVAL NODE │   │ EXECUTION NODE   │
        │ - Wait signal │   │ - Call tools     │
        │ - Check auth  │   │ - Update state   │
        └──────┬────────┘   └────┬─────────────┘
               │                 │
               └────────┬────────┘
                        │
                 ┌──────▼─────────┐
                 │ RESULT NODE    │
                 │ - Format output│
                 │ - Log decision │
                 └──────┬─────────┘
                        │
                 ┌──────▼──────┐
                 │     END     │
                 └─────────────┘
```

### 3. Workflow Engine Design

#### Event-Driven Workflow Model

```
Trigger Types:
├── Schedule (Cron: "0 9 * * 1" → every Monday 9 AM)
├── Webhook (External system: payment processed)
├── Module Event (Candidate hired → trigger onboarding)
└── Manual (User clicks "Run workflow")

Example Workflow: Candidate Onboarding

┌─ EVENT: Candidate Hired (status='OFFER_ACCEPTED')
│
├─► ACTION: Create employee record in HCM
│   └─► Trigger: TalentAgent with action='onboard'
│
├─► ACTION: Schedule IT equipment setup
│   └─► Parallel: Order laptop, configure access
│
├─► CONDITIONAL: If salary > $100K
│   ├─► TRUE: Route to Finance for bonus setup
│   └─► FALSE: Standard salary only
│
├─► HUMAN_GATE: Department head approves onboarding checklist
│   └─► Pause here, wait for approval
│
├─► ACTION: Send welcome email
│   └─► Trigger: MarketFlow notification
│
├─► ACTION: Schedule first 1:1
│   └─► Calendar event in manager's calendar
│
└─► END: Mark workflow complete, log to audit trail
```

#### Workflow Execution Model

```
Workflow State Machine:
┌──────────┐
│ PENDING  │ Waiting for trigger
└─────┬────┘
      │ Trigger received
      ▼
┌──────────┐
│ RUNNING  │ Executing steps
└─────┬────┘
      │ Step complete
      ├─────────────────────────┐
      │                         │
      ▼                         ▼
┌──────────┐            ┌────────────────┐
│ PAUSED   │◄───────────┤ HUMAN_APPROVAL │
└─────┬────┘            └────────────────┘
      │ Resumed              │ Approved/Rejected
      │◄───────────────────┘
      ▼
┌──────────────┐
│ COMPLETED/   │
│ FAILED       │
└──────────────┘
```

### 4. Multi-Tenant Data Isolation

#### Schema-Per-Tenant Approach (Recommended)

```
PostgreSQL Cluster
├── tenant_1_db
│   ├── schema: public
│   │   ├── users
│   │   ├── candidates
│   │   ├── invoices
│   │   ├── workflows
│   │   └── audit_logs
│   └── schema: integrations
│       ├── bamboohr_sync
│       ├── quickbooks_sync
│       └── salesforce_sync
│
├── tenant_2_db
│   ├── schema: public
│   │   ├── users
│   │   ├── ... (same tables)
│   └── schema: integrations
│
└── shared_db
    └── schema: public
        ├── tenants (metadata)
        ├── products (features)
        ├── audit_logs (global)
        └── system_config
```

**Advantages**:
- ✓ Complete isolation (data, backups, compliance)
- ✓ Per-tenant encryption keys
- ✓ Independent scaling
- ✓ Easy GDPR compliance (data deletion)

**Implementation**:
```typescript
// Connection pool per tenant
class TenantDatabaseService {
  private pools: Map<string, Pool> = new Map();
  
  async getConnection(tenantId: string): Promise<Client> {
    if (!this.pools.has(tenantId)) {
      const pool = new Pool({
        connectionString: `postgres://.../${tenantId}_db`
      });
      this.pools.set(tenantId, pool);
    }
    return this.pools.get(tenantId)!.connect();
  }
}
```

### 5. Event Bus Architecture (Kafka)

#### Event Model

```
Topic: omniflow.agent.decisions
├── Event: agent.decision.made
│   ├── agent_id: "talent-agent"
│   ├── action: "candidate_screening"
│   ├── decision: "PROCEED_WITH_TECHNICAL_ASSESSMENT"
│   ├── confidence: 0.92
│   ├── reasoning_chain: [...]
│   ├── timestamp: 2026-03-31T14:22:33Z
│   └── tenant_id: "tenant_001"
│
└── Consumers:
    ├── Audit Logger → audit_logs table
    ├── Notification Service → send alerts
    ├── Metrics Collector → track accuracy
    └── Compliance Checker → flag violations

Topic: omniflow.workflows.executed
├── Event: workflow.step_completed
│   └── Consumed by: Dashboard (real-time UI updates)
└── Event: workflow.failed
    └── Consumed by: Alert Service, Retry Manager

Topic: omniflow.integrations.synced
├── Event: integration.data_synced
│   ├── integration: "quickbooks"
│   ├── records_synced: 1247
│   ├── sync_duration_ms: 3421
│   └── status: "success"
└── Consumed by: Status Dashboard, Metrics
```

### 6. API Design

#### REST API Structure

```
POST   /api/v1/tenant/{tenantId}/agents/{agentId}/execute
       Execute an agent with given context
       
GET    /api/v1/tenant/{tenantId}/agents/{agentId}/history
       Get agent decision history (with reasoning)
       
POST   /api/v1/tenant/{tenantId}/workflows
       Create a new workflow definition
       
POST   /api/v1/tenant/{tenantId}/workflows/{workflowId}/trigger
       Manually trigger a workflow
       
GET    /api/v1/tenant/{tenantId}/workflows/{workflowId}/executions
       Get all executions of a workflow
       
GET    /api/v1/tenant/{tenantId}/integrations/{integrationId}/sync-status
       Check integration sync status
       
POST   /api/v1/tenant/{tenantId}/integrations/{integrationId}/sync-now
       Trigger immediate sync for integration
       
GET    /api/v1/tenant/{tenantId}/audit-logs
       Query audit trail (with filters)
       
POST   /api/v1/tenant/{tenantId}/settings/update
       Update tenant settings (autonomy level, thresholds, etc.)
```

#### Request/Response Example

```json
POST /api/v1/tenant/tenant_001/agents/talent-agent/execute

{
  "action": "screen_candidate",
  "candidate_id": "cand_12345",
  "position_id": "job_98765",
  "context": {
    "screening_level": "technical",
    "min_score_threshold": 0.75
  }
}

Response (202 Accepted - Async):
{
  "execution_id": "exec_abc123",
  "status": "pending",
  "created_at": "2026-03-31T14:22:33Z",
  "estimated_duration_ms": 5000,
  "_links": {
    "self": "/api/v1/executions/exec_abc123",
    "websocket": "wss://omniflow.com/ws/exec_abc123"
  }
}

WebSocket Message (when complete):
{
  "type": "execution_completed",
  "execution_id": "exec_abc123",
  "status": "success",
  "result": {
    "decision": "PROCEED_WITH_TECHNICAL_ASSESSMENT",
    "confidence": 0.92,
    "reasoning": [
      "Resume matches 8/10 job requirements",
      "Culture fit score: 8.2/10",
      "No red flags detected"
    ],
    "approved": false,
    "requires_approval": false,
    "next_step": "Schedule technical assessment"
  }
}
```

### 7. Security & Compliance Model

#### Encryption & Key Management

```
Data at Rest:
├── Database encryption: AES-256 per column
├── Sensitive fields: SSN, API keys, bank accounts
├── Key rotation: Every 90 days
├── Key storage: AWS KMS / HashiCorp Vault

Data in Transit:
├── TLS 1.3 for all connections
├── Certificate pinning for mobile apps
├── API key signing for service-to-service

Audit Trail (Immutable):
├── Event: "agent_decision_made"
│   ├── timestamp (UTC)
│   ├── user_id (who triggered)
│   ├── agent_id
│   ├── action
│   ├── decision
│   ├── reasoning
│   └── approval_status
├── Stored in: Kafka + PostgreSQL (write-once)
└── Retention: 7 years (compliance requirement)
```

#### Compliance Checklist

| Standard | Requirement | Implementation |
|----------|-------------|-----------------|
| **SOC 2 Type II** | Access controls | RBAC + MFA |
| | Encryption | AES-256 + TLS 1.3 |
| | Audit logging | Immutable event trail |
| **GDPR** | Data portability | Export all user data |
| | Right to deletion | Cascade delete with 30-day window |
| | Consent management | Opt-in/out per data type |
| **HIPAA** | Availability | 99.8% SLA |
| | Integrity | Checksum validation |
| | Confidentiality | End-to-end encryption |
| **ISO 27001** | InfoSec policy | Documented & enforced |
| | Incident response | Automated alerts + escalation |

---

## Design Decisions Rationale

### Why LangGraph?

- **Transparency**: Every agent decision includes a reasoning chain
- **Debugging**: State-based execution is easier to trace than black-box chains
- **Controlability**: Can enforce guardrails at each node
- **Resumability**: Crashed agents can resume from last checkpoint
- **Auditability**: Satisfies compliance requirements for explainability

### Why Temporal for Workflows?

- **Durability**: Survives service restarts
- **Visibility**: Complete execution history with timestamps
- **Scalability**: Handles millions of concurrent workflows
- **Retry Logic**: Automatic backoff strategies
- **Human Integration**: Built-in pause/approval mechanisms

### Why Schema-Per-Tenant?

- **Isolation**: No cross-tenant data leaks
- **Compliance**: Easier audit trails & data deletion
- **Performance**: Each tenant has dedicated resources
- **Customization**: Schema can vary per tenant (compliance differences)

---

## Next Steps

1. **Backend Setup**: Initialize Node.js + TypeScript project
2. **Database**: Create PostgreSQL schemas & migrations
3. **Auth Service**: Implement JWT + SAML + TOTP
4. **RBAC Engine**: Build permission checker middleware
5. **Agent Framework**: Create LangGraph base classes
6. **Event Bus**: Set up Kafka topics & consumers
