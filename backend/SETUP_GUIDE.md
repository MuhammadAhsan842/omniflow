"""
Development guide for OmniFlow backend Phase 1 Foundation.

This guide covers setting up and running the infrastructure layer:
- PostgreSQL database with Alembic migrations
- Redis for caching and sessions
- Kafka for event processing
- JWT authentication and RBAC
"""

# 1. SETUP AND INSTALLATION

## Prerequisites
- Python 3.11+
- Docker & Docker Compose
- Git

## Installation Steps

```bash
# Clone repository and navigate to backend
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Create .env file from template
cp .env.example .env
# Edit .env with your configuration
```

## Docker Infrastructure

```bash
# Start all services (PostgreSQL, Redis, Kafka, Zookeeper, Temporal)
docker-compose up -d

# Check service status
docker-compose ps

# View logs
docker-compose logs -f

# Stop all services
docker-compose down
```

# 2. DATABASE SETUP

## Initialize Database

```bash
# Run migrations to create schema
cd backend
alembic upgrade head

# Seed system roles and permissions
python -m src.db.seed

# Verify database
docker-compose exec postgres psql -U omniflow -d omniflow_dev -c "\dt"
```

# 3. RUNNING THE APPLICATION

## Development Server

```bash
cd backend

# Start FastAPI development server (with auto-reload)
python -m src.main

# Server will be available at http://localhost:8000
# API docs: http://localhost:8000/docs
# ReDoc: http://localhost:8000/redoc
```

## Production Server

```bash
# Using Gunicorn with Uvicorn workers
gunicorn src.main:app --workers 4 --worker-class uvicorn.workers.UvicornWorker --bind 0.0.0.0:8000

# Using Uvicorn directly
uvicorn src.main:app --host 0.0.0.0 --port 8000
```

# 4. AUTHENTICATION & TESTING

## Create User Account

```bash
# Using curl
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123!",
    "tenant_id": "default"
  }'
```

## Login and Get Tokens

```bash
# Login endpoint
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "user@example.com",
    "password": "SecurePass123!"
  }'

# Response:
{
  "access_token": "eyJhbGc...",
  "refresh_token": "eyJhbGc...",
  "token_type": "bearer"
}
```

## Using Tokens

```bash
# Use access token in Authorization header
curl -X GET http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer <access_token>"

# Refresh token
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{
    "refresh_token": "<refresh_token>"
  }'
```

# 5. RBAC & PERMISSIONS

## System Roles

After seeding, the following roles are available:
- **Super Admin** - Full access to all modules
- **Ops Manager** - Manage operations across all modules
- **HR Director** - Full access to talent management
- **Finance Manager** - Full access to finance management
- **Sales Lead** - Manage sales opportunities
- **Marketing Head** - Manage marketing campaigns
- **Viewer** - Read-only access to dashboards

## Assigning Roles

```python
# In your application code
from src.auth.service import assign_role_to_user

await assign_role_to_user(
    user_id=user.id,
    role_id=role.id,
    tenant_id=tenant_id,
    db=db
)
```

## Permission Checking

Endpoints are protected with `@require_permission()` decorator:

```python
from src.auth.deps import require_permission

@router.get("/jobs")
async def list_jobs(
    current_user: User = Depends(require_permission("talent:jobs:view"))
):
    # Only users with talent:jobs:view permission can access
    return []
```

# 6. CACHE OPERATIONS

## Redis Connection

Redis is automatically initialized on application startup.

```python
from src.cache.client import get_cache, set_cache, delete_cache

# Set cache value
await set_cache("key:name", "value", ttl=3600)

# Get cache value
value = await get_cache("key:name")

# Delete cache
await delete_cache("key:name")
```

## Caching Decorator

```python
from src.cache.decorators import cache_result

@cache_result(ttl=1800, key_prefix="user_data")
async def get_user_data(user_id: str):
    # Result will be cached for 30 minutes
    return {"user_id": user_id, "data": "..."}
```

# 7. EVENT PROCESSING

## Kafka Topics

Events are published to these topics:
- `omniflow.agent.decision` - AI agent decisions
- `omniflow.workflow.started` - Workflow execution started
- `omniflow.workflow.completed` - Workflow execution completed
- `omniflow.integration.synced` - Integration data synced
- `omniflow.audit.user_login` - User login audit events
- `omniflow.audit.user_created` - User creation audit events

## Publishing Events

```python
from src.events.producer import publish_event, EventType

# Publish event (automatic on startup)
await publish_event(
    event_type=EventType.AUDIT_USER_LOGIN,
    tenant_id="default",
    user_id="user123",
    data={
        "email": "user@example.com",
        "ip_address": "192.168.1.1"
    }
)
```

## Event Consumption

The Kafka consumer runs automatically as a background task on application startup.
Event handlers process events from subscribed topics.

# 8. TROUBLESHOOTING

## Database Connection Issues

```bash
# Check PostgreSQL
docker-compose logs postgres

# Test connection
docker-compose exec postgres psql -U omniflow -d omniflow_dev

# Reset database (careful!)
docker-compose exec postgres dropdb -U omniflow omniflow_dev
docker-compose exec postgres createdb -U omniflow omniflow_dev
alembic upgrade head
python -m src.db.seed
```

## Redis Connection Issues

```bash
# Check Redis
docker-compose logs redis

# Test connection
docker-compose exec redis redis-cli ping
# Should return: PONG

# Clear all cache
docker-compose exec redis redis-cli FLUSHALL
```

## Kafka Issues

```bash
# Check Kafka
docker-compose logs kafka

# List topics
docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list

# Check consumer groups
docker-compose exec kafka kafka-consumer-groups --bootstrap-server localhost:9092 --list
```

## API Testing

```bash
# Check health
curl http://localhost:8000/health

# View OpenAPI docs
# Browser: http://localhost:8000/docs

# Check logs
tail -f backend.log
```

# 9. NEXT STEPS

Phase 1 Foundation is now complete with:
✅ Authentication (JWT + RBAC)
✅ Database (PostgreSQL + Alembic)
✅ Caching (Redis)
✅ Events (Kafka)

Phase 2 begins with:
- Dashboard KPIs and activity feeds
- Detailed module implementation
- Business logic and workflows
- Agent framework integration

# 10. MONITORING

## Application Health

```bash
# Health check endpoint
curl http://localhost:8000/health

# Returns:
{
  "status": "healthy",
  "version": "1.0.0",
  "service": "omniflow-backend"
}
```

## Database Monitoring

```bash
# Check active connections
docker-compose exec postgres psql -U omniflow -d omniflow_dev -c \
  "SELECT pid, usename, application_name, state FROM pg_stat_activity;"

# Check table sizes
docker-compose exec postgres psql -U omniflow -d omniflow_dev -c \
  "SELECT schemaname, tablename, pg_size_pretty(pg_total_relation_size(schemaname||'.'||tablename)) \
   FROM pg_tables WHERE schemaname NOT IN ('pg_catalog', 'information_schema');"
```

## Redis Monitoring

```bash
# Redis info
docker-compose exec redis redis-cli INFO stats

# Memory usage
docker-compose exec redis redis-cli INFO memory

# Key count
docker-compose exec redis redis-cli DBSIZE
```

---

For more information, see:
- ARCHITECTURE.md - System design and components
- RBAC_MODEL.md - Role and permission definitions
- WORKFLOW_ENGINE.md - Workflow execution details
- INTEGRATIONS.md - Third-party integrations
