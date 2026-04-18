# OmniFlow Backend - Python/FastAPI

![OmniFlow](https://img.shields.io/badge/Status-Phase%201%20Complete-brightgreen)
![Python](https://img.shields.io/badge/Python-3.11%2B-blue)
![FastAPI](https://img.shields.io/badge/FastAPI-0.109.0-009688)
![License](https://img.shields.io/badge/License-Proprietary-red)

Unified business automation platform backend built with Python, FastAPI, and LangGraph. Comprehensive RBAC, multi-tenant architecture, event-driven workflows, and AI-powered agents.

## ⚡ Quick Start

```bash
cd backend
python -m venv venv && source venv/bin/activate
pip install -r requirements.txt
docker-compose up -d
alembic upgrade head && python -m src.db.seed
python -m src.main
```

**Server:** http://localhost:8000 | **Docs:** http://localhost:8000/docs

## 📋 Overview

OmniFlow provides comprehensive business automation across 4 modules with 5 AI agents:

- **HR Management** - TalentAgent for hiring, screening, employee management
- **Finance** - FinanceAgent for invoicing, payments, financial analysis
- **Sales** - MarketAgent for opportunity tracking and pipeline management
- **Marketing** - GrowthAgent for campaigns and customer analytics
- **InsightAgent** - Cross-module analytics and insights

### Core Features

✅ **Multi-tenant Architecture** - Complete data isolation per tenant  
✅ **RBAC System** - 7 system roles with fine-grained permissions  
✅ **Event-Driven** - Kafka event bus for async workflows  
✅ **AI Agents** - LangGraph agents with configurable autonomy  
✅ **Workflow Engine** - Temporal for durable, event-triggered execution  
✅ **High Performance** - Redis caching, async operations, connection pooling  

## 📁 Project Structure

```
backend/
├── src/
│   ├── main.py                    # FastAPI app initialization
│   ├── config.py                  # Configuration & settings
│   ├── dependencies.py            # Dependency injection
│   │
│   ├── auth/                      # Authentication & RBAC
│   │   ├── __init__.py
│   │   ├── models.py              # User, Role, Permission models
│   │   ├── service.py             # Auth business logic
│   │   ├── jwt.py                 # JWT handling
│   │   ├── saml.py                # SAML integration
│   │   ├── mfa.py                 # TOTP/MFA
│   │   ├── rbac.py                # Permission checking
│   │   └── routes.py              # Auth endpoints
│   │
│   ├── agents/                    # LangGraph AI Agents
│   │   ├── __init__.py
│   │   ├── base/
│   │   │   ├── state.py           # AgentState base class
│   │   │   ├── executor.py        # Agent execution engine
│   │   │   ├── guardrails.py      # Autonomy & approval checks
│   │   │   └── explainability.py  # Reasoning chain builder
│   │   ├── tools/
│   │   │   ├── module_tools.py    # Module API wrappers
│   │   │   ├── integration_tools.py
│   │   │   └── registry.py        # Tool discovery
│   │   ├── talent/
│   │   │   ├── agent.py           # TalentAgent LangGraph
│   │   │   ├── tools.py
│   │   │   └── prompts.py
│   │   ├── finance/
│   │   │   ├── agent.py           # FinanceAgent LangGraph
│   │   │   ├── tools.py
│   │   │   └── prompts.py
│   │   ├── growth/
│   │   │   ├── agent.py           # GrowthAgent LangGraph
│   │   │   ├── tools.py
│   │   │   └── prompts.py
│   │   ├── market/
│   │   │   ├── agent.py           # MarketAgent LangGraph
│   │   │   ├── tools.py
│   │   │   └── prompts.py
│   │   └── insight/
│   │       ├── agent.py           # InsightAgent LangGraph
│   │       ├── tools.py
│   │       └── prompts.py
│   │
│   ├── workflow/                  # Workflow Engine (Temporal)
│   │   ├── __init__.py
│   │   ├── workflows.py           # Workflow definitions
│   │   ├── activities.py          # Activity implementations
│   │   ├── client.py              # Temporal client wrapper
│   │   ├── models.py              # Workflow state models
│   │   └── routes.py              # Workflow endpoints
│   │
│   ├── modules/                   # Business Modules
│   │   ├── talent/                # TalentFlow (HR)
│   │   │   ├── models.py
│   │   │   ├── service.py
│   │   │   └── routes.py
│   │   ├── finance/               # FinanceFlow
│   │   │   ├── models.py
│   │   │   ├── service.py
│   │   │   └── routes.py
│   │   ├── growth/                # GrowthFlow (Sales)
│   │   │   ├── models.py
│   │   │   ├── service.py
│   │   │   └── routes.py
│   │   ├── market/                # MarketFlow
│   │   │   ├── models.py
│   │   │   ├── service.py
│   │   │   └── routes.py
│   │   └── dashboard/             # Command Center
│   │       ├── models.py
│   │       ├── service.py
│   │       └── routes.py
│   │
│   ├── integrations/              # Third-party Connectors
│   │   ├── __init__.py
│   │   ├── base.py                # IConnector interface
│   │   ├── registry.py            # Connector registry
│   │   ├── orchestrator.py        # Sync orchestration
│   │   ├── bamboohr.py
│   │   ├── quickbooks.py
│   │   ├── salesforce.py
│   │   ├── stripe.py
│   │   ├── slack.py
│   │   ├── google_ads.py
│   │   ├── mailchimp.py
│   │   └── docusign.py
│   │
│   ├── db/
│   │   ├── __init__.py
│   │   ├── session.py             # Database session management
│   │   ├── base.py                # Base SQLAlchemy model
│   │   ├── models.py              # All database models
│   │   ├── migrations/            # Alembic migrations
│   │   └── seed.py                # Database seeding
│   │
│   ├── events/                    # Event Bus (Kafka)
│   │   ├── __init__.py
│   │   ├── producer.py            # Event publisher
│   │   ├── consumer.py            # Event subscriber
│   │   └── schemas.py             # Event schemas
│   │
│   ├── cache/                     # Redis Caching
│   │   ├── __init__.py
│   │   ├── client.py              # Redis connection
│   │   └── decorators.py          # Caching decorators
│   │
│   ├── api/
│   │   ├── __init__.py
│   │   ├── errors.py              # Error handling
│   │   ├── middleware.py          # CORS, logging, etc.
│   │   └── dependencies.py        # FastAPI dependencies
│   │
│   ├── schemas/                   # Pydantic models
│   │   ├── common.py
│   │   ├── auth.py
│   │   ├── talent.py
│   │   ├── finance.py
│   │   ├── growth.py
│   │   ├── market.py
│   │   └── workflow.py
│   │
│   ├── utils/
│   │   ├── __init__.py
│   │   ├── logging.py
│   │   ├── validators.py
│   │   ├── decorators.py
│   │   └── helpers.py
│   │
│   └── tasks/                     # Background tasks
│       ├── __init__.py
│       ├── integration_sync.py
│       ├── agent_runner.py
│       └── scheduler.py
│
├── tests/
│   ├── __init__.py
│   ├── conftest.py                # Pytest fixtures
│   ├── test_auth.py
│   ├── test_agents.py
│   ├── test_workflows.py
│   ├── test_integrations.py
│   └── integration/
│
├── docker/
│   ├── Dockerfile
│   ├── Dockerfile.worker
│   └── entrypoint.sh
│
├── migrations/                    # Alembic migrations
│   ├── versions/
│   └── env.py
│
├── requirements.txt               # Python dependencies
├── pyproject.toml                 # Python project config
├── .env.example                   # Environment template
├── docker-compose.yml             # Local dev environment
└── README.md
```

## Setup

```bash
# Create virtual environment
python3.11 -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your configuration

# Start services (PostgreSQL, Redis, Kafka)
docker-compose up -d

# Run migrations
alembic upgrade head

# Seed database (optional)
python -m src.db.seed

# Start development server
python -m uvicorn src.main:app --reload --host 0.0.0.0 --port 8000
```

## API Documentation

Once running, visit:
- **Swagger UI**: http://localhost:8000/docs
- **ReDoc**: http://localhost:8000/redoc

## Key Features

### Authentication
- JWT tokens with 15-minute expiry + 7-day refresh tokens
- SAML-based SSO integration
- TOTP-based MFA
- Session management with Redis

### RBAC
- 7 system roles (Super Admin, Ops Manager, HR Director, Finance Manager, Sales Lead, Marketing Head, Viewer)
- Fine-grained permission strings ("module:resource:action")
- Permission checking middleware

### AI Agents (LangGraph)
- TalentAgent: Candidate screening, interview scheduling
- FinanceAgent: Invoice matching, payment flagging
- GrowthAgent: Lead scoring, opportunity forecasting
- MarketAgent: Campaign optimization, budget allocation
- InsightAgent: Cross-module analytics

### Workflow Engine
- Event-driven workflow orchestration (Temporal)
- Human-in-the-loop approval gates
- Automatic retry logic
- Complete execution history

### Integrations
- BambooHR (HR data sync)
- QuickBooks (Accounting sync)
- Salesforce (CRM sync)
- Stripe (Payment processing)
- Slack (Notifications)
- Google Ads, Mailchimp, DocuSign

## Development

### Code Style
```bash
# Format code
black src/

# Sort imports
isort src/

# Lint
flake8 src/

# Type checking
mypy src/
```

### Testing
```bash
# Run all tests
pytest

# With coverage
pytest --cov=src/

# Watch mode
pytest-watch
```

### Database Migrations
```bash
# Generate migration
alembic revision --autogenerate -m "Add column X"

# Apply migrations
alembic upgrade head

# Rollback one migration
alembic downgrade -1
```

## Production Deployment

```bash
# Build Docker image
docker build -f docker/Dockerfile -t omniflow-backend:latest .

# Run with Gunicorn
gunicorn src.main:app -w 4 -k uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000
```

## Environment Variables

See `.env.example` for all required variables:
- Database connection string
- Redis connection string
- Kafka brokers
- JWT secret key
- SAML settings
- Integration credentials
- LLM API keys (Anthropic, OpenAI)
- Temporal connection

## Troubleshooting

### Database connection issues
```bash
# Check PostgreSQL
psql -U omniflow -h localhost -d omniflow

# View migration status
alembic current
```

### Redis connection issues
```bash
# Test Redis
redis-cli ping
```

### Kafka issues
```bash
# Check broker status
kafka-topics.sh --list --bootstrap-server localhost:9092
```

## Documentation

- [Architecture](../docs/ARCHITECTURE.md)
- [AI Agents with LangGraph](../docs/AI_AGENTS.md)
- [RBAC Model](../docs/RBAC_MODEL.md)
- [Workflow Engine](../docs/WORKFLOW_ENGINE.md)
- [Integrations](../docs/INTEGRATIONS.md)
