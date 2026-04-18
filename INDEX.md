# OmniFlow Project Index

## 📋 Quick Navigation

### 📚 Core Documentation (Start Here)
1. **[IMPLEMENTATION_SUMMARY.md](./IMPLEMENTATION_SUMMARY.md)** - Complete project overview & status
2. **[README.md](./README.md)** - Main project README
3. **[ROADMAP.md](./ROADMAP.md)** - 28-week implementation timeline

### 🏗️ Architecture Documentation
1. **[docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md)** - 5-layer system design
   - System layers (UI, API, Agents, Integrations, Data)
   - Multi-tenant strategy (schema-per-tenant)
   - API design patterns
   - Security model

2. **[docs/AI_AGENTS.md](./docs/AI_AGENTS.md)** - LangGraph Agent Implementation
   - Agent state machine design
   - All 5 agents (Talent, Finance, Growth, Market, Insight)
   - Guardrails & autonomy levels
   - Explainability & audit trail

3. **[docs/RBAC_MODEL.md](./docs/RBAC_MODEL.md)** - Permission System
   - 7 system roles & permissions matrix
   - Permission string format
   - Database schema
   - Runtime permission checking

4. **[docs/WORKFLOW_ENGINE.md](./docs/WORKFLOW_ENGINE.md)** - Temporal Workflows
   - Event-driven workflow model
   - Workflow execution with Python
   - Human approval gates
   - Activity implementations

5. **[docs/INTEGRATIONS.md](./docs/INTEGRATIONS.md)** - Connector Patterns
   - IConnector interface
   - 8+ integration implementations
   - BambooHR, QuickBooks, Salesforce, Stripe, Slack, etc.
   - Sync orchestration

### 💻 Backend (Python/FastAPI)

**[backend/README.md](./backend/README.md)** - Backend Setup & Development
- Project structure
- Local setup instructions
- API endpoint overview
- Development commands

**Key Files**:
- `backend/requirements.txt` - Python dependencies
- `backend/src/main.py` - FastAPI application
- `backend/src/config.py` - Configuration
- `backend/docker-compose.yml` - Local environment
- `backend/.env.example` - Environment template

**Modules**:
- `backend/src/auth/` - RBAC + JWT + SAML + TOTP
- `backend/src/agents/` - LangGraph AI agents
- `backend/src/workflow/` - Temporal workflow engine
- `backend/src/modules/` - Business modules (talent, finance, growth, market)
- `backend/src/integrations/` - Third-party connectors
- `backend/src/db/` - Database models & migrations

### 🎨 Frontend (Next.js/React)

**[frontend/package.json](./frontend/package.json)** - Frontend Dependencies
- Next.js 15, React 19
- TailwindCSS, Shadcn UI
- TanStack Query, Zustand
- Testing setup

---

## 🎯 Implementation Phases

### ✅ Phase 1: Foundation (Weeks 1–6)
**Status**: Planning
- Authentication (JWT + SAML + TOTP)
- RBAC engine
- Design system
- Database setup
- Event bus (Kafka)

### Phase 2: Core Product (Weeks 7–14)
**Status**: Ready to Start
- Command Center dashboard
- TalentFlow module
- FinanceFlow module
- Workflow Engine v1
- BambooHR & QuickBooks integration

### Phase 3: Scale (Weeks 15–22)
**Status**: Design Complete
- GrowthFlow module
- MarketFlow module
- All 5 AI agents
- Full integration layer
- InsightAgent

### Phase 4: Hardening (Weeks 23–28)
**Status**: Design Complete
- Security & compliance
- Observability
- Performance tuning
- Launch preparation

---

## 🚀 Getting Started

### Prerequisites
```bash
# Check versions
python3 --version  # >= 3.11
node --version     # >= 18
docker --version
docker-compose --version
```

### Quick Setup
```bash
# 1. Backend setup
cd backend
docker-compose up -d           # Start services
python3.11 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
python -m uvicorn src.main:app --reload

# 2. Frontend setup (new terminal)
cd frontend
npm install
npm run dev

# 3. Access
# Frontend: http://localhost:3000
# API: http://localhost:8000
# Docs: http://localhost:8000/docs
```

---

## 📊 Tech Stack at a Glance

| Layer | Technology |
|-------|-----------|
| **Frontend** | Next.js 15, React 19, TypeScript |
| **Backend** | Python 3.11+, FastAPI, Starlette |
| **AI/ML** | LangGraph, Anthropic Claude, OpenAI |
| **Workflows** | Temporal (Python SDK) |
| **Database** | PostgreSQL (schema-per-tenant) |
| **Cache** | Redis |
| **Events** | Kafka |
| **Auth** | JWT + SAML + TOTP |
| **Deployment** | Docker, Kubernetes, AWS/GCP |

---

## 🔐 Security & Compliance

- **SOC 2 Type II**: Planned
- **GDPR**: Planned
- **HIPAA**: 99.8% uptime SLA
- **ISO 27001**: In progress
- **Encryption**: AES-256 at rest, TLS 1.3 in transit
- **Audit**: Immutable event logs (Kafka)

---

## 📈 Performance Targets

- API latency (p95): <100ms
- Agent decision time: <1s
- Uptime SLA: 99.8%
- Agent accuracy: >95%
- Error rate: <0.1%

---

## 👥 Team Structure

- **2 Frontend Engineers**: UI + design system
- **3 Backend Engineers**: Platform + workflow + integrations
- **2 AI/ML Engineers**: Agents + LLM orchestration
- **1 DevOps Engineer**: Infrastructure
- **1 Product Manager**: Vision
- **1 QA Engineer**: Testing
- **0.5 Security Consultant**: Compliance

---

## 📚 API Documentation

Once backend is running:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

Main endpoints:
- `POST /api/v1/auth/login` - User authentication
- `GET /api/v1/dashboard/kpis` - Dashboard KPIs
- `GET/POST /api/v1/talent/jobs` - Job management
- `GET/POST /api/v1/finance/invoices` - Invoice management
- `POST /api/v1/workflows/trigger` - Start workflows

---

## 🔗 Key Files Reference

### Configuration
- `.env.example` - Environment variables template
- `backend/config.py` - Python settings
- `backend/pyproject.toml` - Python project config

### Database
- `backend/src/db/base.py` - Base model classes
- `backend/src/db/session.py` - Session management
- `backend/src/db/models.py` - All database models

### API
- `backend/src/main.py` - FastAPI app
- `backend/src/api/middleware.py` - Middleware
- `backend/src/api/errors.py` - Error handling

### Authentication
- `backend/src/auth/jwt.py` - JWT handling
- `backend/src/auth/rbac.py` - Permission checking
- `backend/src/auth/mfa.py` - TOTP support

### Agents
- `backend/src/agents/base/state.py` - Agent state
- `backend/src/agents/base/executor.py` - Execution engine
- `backend/src/agents/talent/agent.py` - TalentAgent
- `backend/src/agents/finance/agent.py` - FinanceAgent
- `backend/src/agents/growth/agent.py` - GrowthAgent
- `backend/src/agents/market/agent.py` - MarketAgent
- `backend/src/agents/insight/agent.py` - InsightAgent

### Workflows
- `backend/src/workflow/workflows.py` - Workflow definitions
- `backend/src/workflow/activities.py` - Activity implementations
- `backend/src/workflow/client.py` - Temporal client

### Integrations
- `backend/src/integrations/base.py` - IConnector interface
- `backend/src/integrations/bamboohr.py` - BambooHR connector
- `backend/src/integrations/quickbooks.py` - QuickBooks connector
- `backend/src/integrations/salesforce.py` - Salesforce connector
- `backend/src/integrations/stripe.py` - Stripe connector

---

## 🎓 Learning Path

1. Read [IMPLEMENTATION_SUMMARY.md](./IMPLEMENTATION_SUMMARY.md) for overview
2. Study [docs/ARCHITECTURE.md](./docs/ARCHITECTURE.md) for system design
3. Review [docs/AI_AGENTS.md](./docs/AI_AGENTS.md) for agent architecture
4. Understand [docs/RBAC_MODEL.md](./docs/RBAC_MODEL.md) for permissions
5. Learn [docs/WORKFLOW_ENGINE.md](./docs/WORKFLOW_ENGINE.md) for workflows
6. Check [docs/INTEGRATIONS.md](./docs/INTEGRATIONS.md) for connectors
7. Follow [backend/README.md](./backend/README.md) for setup
8. Review [ROADMAP.md](./ROADMAP.md) for timeline

---

## 🚨 Important Notes

- ⚠️ All API keys and secrets are in `.env.example` - change defaults for production
- ⚠️ Database uses schema-per-tenant isolation - ensure proper connection pooling
- ⚠️ LLM calls (Claude/OpenAI) require API keys - set in `.env`
- ⚠️ Temporal server must be running for workflow engine
- ⚠️ Kafka must be configured for event bus functionality

---

## 📞 Support

- **Documentation**: See `/docs` directory
- **API Reference**: http://localhost:8000/docs
- **Issues**: Create GitHub issue
- **Questions**: Check existing docs first

---

**Last Updated**: March 31, 2026
**Status**: 🟢 Ready for Development
**Phase**: 1/4 (Foundation - Planning)
