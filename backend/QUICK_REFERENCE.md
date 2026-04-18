# OmniFlow Backend - Quick Reference Guide

## Starting the Development Environment

```bash
# 1. Navigate to backend
cd backend

# 2. Activate virtual environment
source venv/bin/activate

# 3. Start infrastructure (Docker)
docker-compose up -d

# 4. Run migrations
alembic upgrade head

# 5. Seed system roles
python -m src.db.seed

# 6. Start development server
python -m src.main
```

## Common Operations

### User Management

```python
# Create user
from src.auth.service import create_user
user = await create_user("user@example.com", "password", "tenant_id", db)

# Get user by email
from src.auth.service import get_user_by_email
user = await get_user_by_email("user@example.com", db)

# Authenticate user
from src.auth.service import authenticate_user
user = await authenticate_user("user@example.com", "password", db)

# Assign role to user
from src.auth.service import assign_role_to_user
await assign_role_to_user(user_id, role_id, tenant_id, db)
```

### Permission Checking

```python
# In route handler
from src.auth.deps import require_permission

@router.get("/data")
async def get_data(current_user: User = Depends(require_permission("module:resource:action"))):
    return {"data": "..."}

# Manual check in code
from src.auth.rbac import has_permission
allowed = await has_permission(user_id, "module:resource:action", db)
```

### Caching

```python
from src.cache.client import get_cache, set_cache, delete_cache
from src.cache.decorators import cache_result

# Manual operations
await set_cache("key", "value", ttl=3600)
value = await get_cache("key")
await delete_cache("key")

# Decorator
@cache_result(ttl=1800, key_prefix="data")
async def get_expensive_data():
    return await db.query(...)
```

### Event Publishing

```python
from src.events.producer import publish_event, EventType

# Publish event
await publish_event(
    event_type=EventType.AUDIT_USER_LOGIN,
    tenant_id="default",
    user_id="user123",
    data={"email": "user@example.com"}
)
```

### Database Queries

```python
from sqlalchemy import select
from src.auth.models import User
from src.db.session import get_db

# Get session
async with get_db() as db:
    # Query
    stmt = select(User).where(User.tenant_id == "default")
    result = await db.execute(stmt)
    users = result.scalars().all()
```

## Permission Format

`module:resource:action`

### Common Permissions

**Talent Module:**
- `talent:jobs:view` - View jobs
- `talent:jobs:create` - Create jobs
- `talent:jobs:update` - Update jobs
- `talent:jobs:delete` - Delete jobs
- `talent:candidates:view` - View candidates
- `talent:candidates:create` - Create candidates
- `talent:candidates:screen` - Screen candidates

**Finance Module:**
- `finance:invoices:view` - View invoices
- `finance:invoices:create` - Create invoices
- `finance:invoices:pay` - Pay invoices
- `finance:payments:view` - View payments
- `finance:payments:approve` - Approve payments

**Sales Module:**
- `sales:opportunities:view` - View opportunities
- `sales:opportunities:create` - Create opportunities
- `sales:deals:view` - View deals
- `sales:pipeline:view` - View pipeline

**Marketing Module:**
- `marketing:campaigns:view` - View campaigns
- `marketing:campaigns:create` - Create campaigns
- `marketing:campaigns:launch` - Launch campaigns
- `marketing:analytics:view` - View analytics

**Dashboard Module:**
- `dashboard:kpis:view` - View KPIs
- `dashboard:activity:view` - View activity feed

**Wildcard Support:**
- `talent:*:*` - All talent permissions
- `*:*:*` - All permissions (Super Admin)

## System Roles

| Role | Permissions |
|------|-------------|
| Super Admin | `*:*:*` |
| Ops Manager | All operations across modules + dashboard |
| HR Director | All talent operations + dashboard KPIs |
| Finance Manager | All finance operations + dashboard KPIs |
| Sales Lead | Sales operations + pipeline view |
| Marketing Head | Marketing operations + analytics |
| Viewer | Read-only dashboard + reports |

## API Endpoints

### Authentication
- `POST /api/v1/auth/login` - Login with credentials
- `POST /api/v1/auth/register` - Create new account
- `POST /api/v1/auth/refresh` - Refresh access token
- `POST /api/v1/auth/logout` - Logout
- `GET /api/v1/auth/me` - Get current user

### Dashboard
- `GET /api/v1/dashboard/kpis` - Get KPIs
- `GET /api/v1/dashboard/activity-feed` - Get activity

### Talent
- `GET /api/v1/talent/jobs` - List jobs
- `POST /api/v1/talent/jobs` - Create job
- `GET /api/v1/talent/candidates` - List candidates
- `POST /api/v1/talent/candidates` - Add candidate

### Finance
- `GET /api/v1/finance/invoices` - List invoices
- `POST /api/v1/finance/invoices` - Create invoice
- `GET /api/v1/finance/payments` - List payments
- `POST /api/v1/finance/payments` - Create payment

### Workflows
- `POST /api/v1/workflows/trigger` - Trigger workflow
- `GET /api/v1/workflows/{id}/status` - Get status
- `POST /api/v1/workflows/{id}/approve` - Approve

## Environment Variables

Key configuration in `.env`:

```
# Database
DATABASE_URL=postgresql+asyncpg://omniflow:password@localhost:5432/omniflow_dev

# Cache
REDIS_URL=redis://localhost:6379

# Events
KAFKA_BROKERS=localhost:9092

# Auth
JWT_SECRET_KEY=your-secret-key-here
JWT_ALGORITHM=HS256
JWT_EXPIRY_MINUTES=15

# CORS
CORS_ORIGINS=http://localhost:3000,http://localhost:3001

# LLM Keys
OPENAI_API_KEY=sk-...
ANTHROPIC_API_KEY=sk-...

# Integration Credentials
BAMBOOHR_API_KEY=...
QUICKBOOKS_API_KEY=...
SALESFORCE_API_KEY=...
STRIPE_API_KEY=...
```

## Docker Commands

```bash
# Start all services
docker-compose up -d

# Stop all services
docker-compose down

# View logs
docker-compose logs -f [service_name]

# Access PostgreSQL
docker-compose exec postgres psql -U omniflow -d omniflow_dev

# Access Redis
docker-compose exec redis redis-cli

# Access Kafka
docker-compose exec kafka kafka-console-consumer --bootstrap-server localhost:9092 --topic [topic_name]
```

## Testing Endpoints

### Register User
```bash
curl -X POST http://localhost:8000/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "Test123!",
    "tenant_id": "default"
  }'
```

### Login
```bash
curl -X POST http://localhost:8000/api/v1/auth/login \
  -H "Content-Type: application/json" \
  -d '{
    "email": "test@example.com",
    "password": "Test123!"
  }'
```

### Protected Route
```bash
curl -X GET http://localhost:8000/api/v1/auth/me \
  -H "Authorization: Bearer <access_token>"
```

### Refresh Token
```bash
curl -X POST http://localhost:8000/api/v1/auth/refresh \
  -H "Content-Type: application/json" \
  -d '{"refresh_token": "<refresh_token>"}'
```

## File Locations

| Purpose | File |
|---------|------|
| Main app | `src/main.py` |
| Config | `src/config.py` |
| Auth models | `src/auth/models.py` |
| Auth routes | `src/auth/routes.py` |
| RBAC logic | `src/auth/rbac.py` |
| JWT helpers | `src/auth/jwt.py` |
| Database | `src/db/session.py` |
| Cache client | `src/cache/client.py` |
| Events | `src/events/producer.py`, `consumer.py` |
| Middleware | `src/api/middleware.py` |
| Migrations | `migrations/` |
| Requirements | `requirements.txt` |
| Docker | `docker-compose.yml` |

## Debugging Tips

### Check if Redis is running
```bash
docker-compose exec redis redis-cli ping
# Should return: PONG
```

### Check if Kafka is running
```bash
docker-compose exec kafka kafka-topics --bootstrap-server localhost:9092 --list
```

### Check database connection
```bash
docker-compose exec postgres psql -U omniflow -d omniflow_dev -c "SELECT COUNT(*) FROM users;"
```

### View application logs
```bash
docker-compose logs backend
# or for live updates
docker-compose logs -f backend
```

### Reset database
```bash
docker-compose down -v  # Remove volumes
docker-compose up -d
alembic upgrade head
python -m src.db.seed
```

## Code Style

- **Formatter:** Black (line length: 100)
- **Import Sort:** isort (multi-line mode)
- **Type Checking:** mypy

```bash
# Format code
black src/

# Sort imports
isort src/

# Type check
mypy src/
```

## Adding New Endpoint

```python
from fastapi import APIRouter, Depends
from src.auth.models import User
from src.auth.deps import require_permission, get_current_user

router = APIRouter()

@router.get("/data")
async def get_data(
    current_user: User = Depends(require_permission("module:resource:view"))
):
    """Get data endpoint."""
    return {
        "data": "...",
        "user_id": current_user.id,
        "tenant_id": current_user.tenant_id
    }
```

## Adding New Permission

1. Add to RBAC_MODEL.md documentation
2. Add to role definition in `src/db/seed.py`
3. Add @require_permission() to endpoint
4. Re-run seed: `python -m src.db.seed`

## Adding New Kafka Event

1. Add EventType to `src/events/producer.py`
2. Create handler in `src/events/consumer.py`
3. Register in HANDLERS dict
4. Publish event with `publish_event()`

---

**Last Updated:** Phase 1 Complete
**Version:** 1.0.0
