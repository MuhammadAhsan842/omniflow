# OmniFlow — Unified Business Automation Platform

A multi-tenant SaaS platform for enterprise business automation, unifying four business domains (HR, Finance, Sales, Marketing) with AI-powered agents, RBAC, and third-party integrations.

## Architecture Overview

OmniFlow consists of 5 logical layers:

```
┌─────────────────────────────────────────────────────────────┐
│  UI Layer (React/Next.js)                                   │
│  - Command Center Dashboard                                 │
│  - TalentFlow (HR), FinanceFlow, GrowthFlow, MarketFlow    │
│  - Settings & Admin                                         │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  Workflow & API Layer (Node.js/TypeScript)                 │
│  - REST/GraphQL APIs                                        │
│  - Workflow Engine (Temporal/Durable Execution)            │
│  - RBAC & Authentication                                   │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  AI Agent Layer (LangGraph)                                 │
│  - TalentAgent, FinanceAgent, GrowthAgent, MarketAgent     │
│  - InsightAgent (cross-functional analytics)               │
│  - Reasoning loops, tool access, guardrails                │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  Integration Layer (Connectors)                             │
│  - BambooHR, QuickBooks, Salesforce, Stripe, Slack, etc.  │
│  - Unified connector interface                              │
│  - Real-time + scheduled sync orchestration                │
└─────────────────────────────────────────────────────────────┘
                            ↓
┌─────────────────────────────────────────────────────────────┐
│  Data Layer (PostgreSQL + Redis + Kafka)                   │
│  - Multi-tenant schema isolation (RLS or schema-per-tenant)│
│  - Event bus for all agent/workflow events                 │
│  - Session & cache management                              │
└─────────────────────────────────────────────────────────────┘
```

## Project Structure

```
omniflow/
├── docs/
│   ├── ARCHITECTURE.md           # Detailed architecture & design decisions
│   ├── PHASE_1_FOUNDATION.md     # Foundation phase implementation guide
│   ├── PHASE_2_MODULES.md        # Dashboard & first two modules
│   ├── PHASE_3_SCALE.md          # Remaining modules & integrations
│   ├── PHASE_4_HARDENING.md      # Production & compliance
│   ├── RBAC_MODEL.md             # Role-based access control design
│   ├── AI_AGENTS.md              # LangGraph agent architecture
│   ├── WORKFLOW_ENGINE.md        # Workflow orchestration design
│   └── INTEGRATIONS.md           # Integration connector patterns
│
├── backend/                      # Node.js/TypeScript backend
│   ├── src/
│   │   ├── auth/                 # RBAC, JWT, SAML, MFA
│   │   ├── core/                 # Core APIs, middleware
│   │   ├── agents/               # LangGraph-based AI agents
│   │   ├── workflow/             # Workflow engine & orchestration
│   │   ├── modules/              # Module-specific logic
│   │   │   ├── talent/           # TalentFlow (HR)
│   │   │   ├── finance/          # FinanceFlow
│   │   │   ├── growth/           # GrowthFlow (Sales)
│   │   │   └── market/           # MarketFlow
│   │   ├── integrations/         # Third-party connectors
│   │   ├── db/                   # Database schemas & migrations
│   │   └── utils/                # Shared utilities
│   ├── tests/
│   ├── docker/
│   └── package.json
│
├── frontend/                     # Next.js frontend
│   ├── src/
│   │   ├── components/           # Design system components
│   │   ├── pages/                # Next.js pages
│   │   ├── modules/              # Module UIs
│   │   ├── hooks/                # React hooks
│   │   ├── utils/                # Frontend utilities
│   │   └── styles/               # Tailwind config & theme
│   ├── tests/
│   └── package.json
│
├── infra/                        # Infrastructure as Code
│   ├── terraform/                # AWS/GCP infrastructure
│   ├── kubernetes/               # K8s manifests
│   ├── docker-compose.yml        # Local development
│   └── monitoring/               # Observability setup
│
└── ROADMAP.md                    # 28-week implementation timeline
```

## Tech Stack

### Frontend
- **Framework**: Next.js 15+ (React 19)
- **UI Components**: Shadcn/ui + custom design system
- **Styling**: Tailwind CSS
- **Typography**: Sora + IBM Plex Mono
- **State Management**: TanStack Query + Zustand
- **Charts**: Recharts

### Backend
- **Runtime**: Python 3.11+
- **Framework**: FastAPI + Starlette
- **Language**: Python (type-hinted)
- **ORM**: SQLAlchemy + Alembic
- **AI Agents**: LangGraph (native Python agents)
- **Workflow Engine**: Temporal (Python SDK) or Airflow
- **Cache/Session**: Redis
- **Event Bus**: Apache Kafka (or AWS SQS)
- **Authentication**: JWT + SAML + TOTP
- **Async**: AsyncIO + Uvicorn

### Data
- **Primary DB**: PostgreSQL (multi-tenant schema)
- **Cache**: Redis
- **Event Stream**: Kafka
- **File Storage**: S3/GCS

### Deployment
- **Containerization**: Docker
- **Orchestration**: Kubernetes / Docker Swarm
- **Cloud**: AWS (ECS/EKS) or GCP (GKE)
- **CI/CD**: GitHub Actions / GitLab CI

### Observability
- **Tracing**: OpenTelemetry + Jaeger
- **Logging**: ELK Stack or Datadog
- **Metrics**: Prometheus + Grafana
- **Uptime**: Pingdom / Custom monitoring

## Core Features

### RBAC (Role-Based Access Control)
- 7 roles: Super Admin, Ops Manager, HR Director, Finance Manager, Sales Lead, Marketing Head, Viewer
- Fine-grained permissions per module and action
- JWT + refresh tokens
- SAML-based SSO
- TOTP-based MFA

### AI Agents (LangGraph)
- **TalentAgent**: Candidate screening, onboarding, performance reviews
- **FinanceAgent**: Invoice matching, payment flagging, anomaly detection
- **GrowthAgent**: Lead scoring, follow-up scheduling, pipeline alerts
- **MarketAgent**: Campaign optimization, budget reallocation
- **InsightAgent**: Cross-functional insights & analytics

**Agent Features**:
- Configurable autonomy level
- Dynamic approval thresholds ($10K default)
- Always-on explainability (reasoning chains)
- 72-hour rollback window
- Tool access to module APIs
- Human-in-the-loop escalation

### Workflow Engine
- Event-driven triggers (schedule, webhook, module event)
- Conditional branching logic
- Human pause points & approval gates
- Cross-module orchestration
- Retry logic & error handling
- Audit trail

### Integrations
- **HR**: BambooHR (hourly sync)
- **Finance**: QuickBooks (real-time), Stripe (real-time)
- **Sales**: Salesforce (real-time), DocuSign (event-driven)
- **Marketing**: Google Ads (hourly), Mailchimp (real-time), Slack (all modules)

### Compliance & Security
- SOC 2 Type II
- GDPR compliance
- HIPAA availability
- ISO 27001 (in progress)
- AES-256 encryption at rest
- Session timeouts (30 min)
- API key rotation (90-day)
- Audit logging for all decisions
- 99.8% uptime SLA

## Implementation Timeline (28 Weeks)

| Phase | Duration | Focus |
|-------|----------|-------|
| **1: Foundation** | Weeks 1–6 | Auth, RBAC, Design System, Data Layer, Event Bus |
| **2: Core** | Weeks 7–14 | Dashboard, TalentFlow, FinanceFlow, Workflow Engine |
| **3: Scale** | Weeks 15–22 | GrowthFlow, MarketFlow, Full Integrations |
| **4: Hardening** | Weeks 23–28 | Security, Compliance, Observability, Launch Prep |

## Team Structure (Recommended)

- **2 Frontend Engineers**: UI + design system
- **3 Backend Engineers**: Core platform, workflow, integrations
- **2 AI/ML Engineers**: LangGraph agents, LLM orchestration
- **1 DevOps/Infrastructure Engineer**: K8s, AWS/GCP, CI/CD
- **1 Product Manager**: Vision & prioritization
- **1 QA Engineer**: Testing & quality
- **0.5 Security Consultant**: Compliance audit prep

## Getting Started

### Local Development

```bash
# Clone and setup
git clone <repo>
cd omniflow

# Backend (Python)
cd backend
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
docker-compose up -d  # PostgreSQL, Redis, Kafka
python -m alembic upgrade head
python -m uvicorn src.main:app --reload

# Frontend
cd ../frontend
npm install
npm run dev

# Navigate to http://localhost:3000
```

### Key Decisions

1. **Multi-tenancy**: Schema-per-tenant for better isolation (compliance requirement)
2. **AI Framework**: LangGraph for transparent, debuggable agent reasoning
3. **Workflow Orchestration**: Temporal for durability and reliability
4. **Event Bus**: Kafka for scalability and replay capability
5. **API Design**: REST for simplicity, GraphQL for complex queries (optional)

## Documentation Modules

- [Architecture Deep Dive](./docs/ARCHITECTURE.md)
- [AI Agents with LangGraph](./docs/AI_AGENTS.md)
- [RBAC Implementation](./docs/RBAC_MODEL.md)
- [Workflow Engine Design](./docs/WORKFLOW_ENGINE.md)
- [Integration Patterns](./docs/INTEGRATIONS.md)
- [Security & Compliance](./docs/PHASE_4_HARDENING.md)

## Next Steps

1. **Review Architecture**: Read `ARCHITECTURE.md`
2. **Start Phase 1**: Set up foundation (auth, design system, data layer)
3. **Build Agents**: Implement LangGraph agent framework
4. **Create Modules**: Build dashboard and first two modules
5. **Add Integrations**: Connect external platforms

---

**Status**: Project initialization complete. Ready to begin Phase 1 implementation.
