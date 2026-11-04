"""OmniFlow FastAPI Application"""

import asyncio
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from fastapi.responses import JSONResponse

from src.config import settings
from src.api.middleware import LoggingMiddleware, ErrorHandlingMiddleware
from src.api.system_routes import router as system_router
from src.auth.routes import router as auth_router
from src.auth.rbac_routes import router as rbac_router
from src.modules.dashboard.routes import router as dashboard_router
from src.modules.talent.routes import router as talent_router
from src.modules.finance.routes import router as finance_router
from src.modules.sales.routes import router as sales_router
from src.modules.marketing.routes import router as marketing_router
from src.modules.purelens.routes import router as purelens_router
from src.workflow.routes import router as workflow_router
from src.workflow.omni_routes import router as omni_platform_router
from src.workflow.process_intel_routes import router as process_intel_router
from src.agents.routes import router as agents_router
from src.integrations.bridge_routes import router as integrations_bridge_router
from src.analytics.routes import router as analytics_router
from src.executive.routes import router as executive_router
from src.executive.planning_api import router as executive_planning_router
from src.analytics.oauth_routes import router as analytics_oauth_router
from src.analytics.ml_routes import router as analytics_ml_router
from src.integrations.extras_routes import router as integrations_extras_router
from src.workflow.omni_custom_routes import router as omni_custom_router

# Optional imports for Redis and Kafka (may fail on Python 3.13+ or when deps break)
try:
    from src.cache.client import RedisClient
    HAS_REDIS = True
except Exception:
    HAS_REDIS = False
    class RedisClient:
        @classmethod
        async def get_instance(cls): raise RuntimeError("Redis not available")
        @classmethod
        async def close(cls): pass

try:
    from src.events.producer import KafkaProducer
    from src.events.consumer import create_consumer
    HAS_KAFKA = True
except Exception:
    HAS_KAFKA = False
    class KafkaProducer:
        @classmethod
        async def get_instance(cls): raise RuntimeError("Kafka not available")
        @classmethod
        async def close(cls): pass
    async def create_consumer(topics): raise RuntimeError("Kafka not available")

logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Startup and shutdown events"""
    consumer_task = None
    schedule_worker_task = None
    schedule_stop = asyncio.Event()
    sync_worker_task = None
    sync_stop = asyncio.Event()

    # Startup
    logger.info("🚀 Starting OmniFlow backend...")

    try:
        from src.agents.dev_stack_bootstrap import try_auto_start_dev_stack

        await try_auto_start_dev_stack()
    except Exception as e:
        logger.debug("dev stack bootstrap skipped: %s", e)

    # Initialize services in parallel with timeouts to prevent hanging
    try:
        # Initialize Redis connection with timeout
        await asyncio.wait_for(RedisClient.get_instance(), timeout=2.0)
        logger.info("✓ Redis connected")
    except Exception as e:
        logger.error(f"✗ Redis initialization skipped/failed: {e}")
    
    try:
        # Initialize Kafka producer with timeout
        await asyncio.wait_for(KafkaProducer.get_instance(), timeout=2.0)
        logger.info("✓ Kafka producer initialized")
    except Exception as e:
        logger.error(f"✗ Kafka initialization skipped/failed: {e}")
    
    try:
        from src.db.session import engine as _db_engine
        from src.workflow.omni_models import ensure_omni_tables

        await asyncio.wait_for(ensure_omni_tables(_db_engine), timeout=10.0)
        logger.info("✓ Omni platform DDL ensured")
    except Exception as e:
        logger.error(f"✗ Omni platform DDL skipped/failed: {e}")

    try:
        from src.db.session import engine as _db_engine
        from src.modules.sales.service import ensure_sales_tables
        from src.modules.marketing.service import ensure_marketing_tables

        await asyncio.wait_for(ensure_sales_tables(_db_engine), timeout=10.0)
        await asyncio.wait_for(ensure_marketing_tables(_db_engine), timeout=10.0)
        from src.modules.purelens.service import ensure_purelens_tables

        await asyncio.wait_for(ensure_purelens_tables(_db_engine), timeout=10.0)
        logger.info("✓ Sales + Marketing + PureLens module DDL ensured")
    except Exception as e:
        logger.error(f"✗ Sales/Marketing DDL skipped/failed: {e}")

    try:
        # Start Kafka consumer for event processing
        event_topics = [
            "omniflow.agent.decision",
            "omniflow.workflow.started",
            "omniflow.workflow.completed",
            "omniflow.integration.synced",
            "omniflow.audit.user_login",
            "omniflow.audit.user_created",
        ]
        consumer = await asyncio.wait_for(create_consumer(event_topics), timeout=2.0)
        consumer_task = asyncio.create_task(consumer.process_events())
        logger.info("✓ Kafka consumer started")
    except Exception as e:
        logger.error(f"✗ Kafka consumer skipped/failed: {e}")
        consumer_task = None

    try:
        if getattr(settings, "OMNI_SCHEDULE_WORKER_ENABLED", True):
            from src.analytics.schedule_worker import schedule_worker_loop

            schedule_worker_task = asyncio.create_task(schedule_worker_loop(schedule_stop))
            logger.info("✓ Report schedule worker started")
    except Exception as e:
        logger.error(f"✗ Report schedule worker skipped/failed: {e}")

    try:
        if getattr(settings, "OMNI_SYNC_WORKER_ENABLED", True):
            from src.integrations.sync_worker import sync_worker_loop

            sync_worker_task = asyncio.create_task(sync_worker_loop(sync_stop))
            logger.info("✓ Integration sync worker started")
    except Exception as e:
        logger.error(f"✗ Sync worker skipped/failed: {e}")

    yield
    
    # Shutdown
    logger.info("🛑 Shutting down OmniFlow backend...")
    try:
        from src.workflow.wait_event_bus import close_async_redis

        await close_async_redis()
        logger.info("✓ Omni Redis async client closed")
    except Exception as e:
        logger.debug("Omni Redis close: %s", e)
    
    try:
        await RedisClient.close()
        logger.info("✓ Redis closed")
    except Exception as e:
        logger.error(f"✗ Redis shutdown failed: {e}")
    
    try:
        await KafkaProducer.close()
        logger.info("✓ Kafka producer closed")
    except Exception as e:
        logger.error(f"✗ Kafka producer shutdown failed: {e}")
    
    if consumer_task:
        consumer_task.cancel()
        try:
            await consumer_task
        except asyncio.CancelledError:
            logger.info("✓ Kafka consumer stopped")

    if schedule_worker_task:
        schedule_stop.set()
        schedule_worker_task.cancel()
        try:
            await schedule_worker_task
        except asyncio.CancelledError:
            logger.info("✓ Report schedule worker stopped")

    if sync_worker_task:
        sync_stop.set()
        sync_worker_task.cancel()
        try:
            await sync_worker_task
        except asyncio.CancelledError:
            logger.info("✓ Integration sync worker stopped")


app = FastAPI(
    title="OmniFlow API",
    description="Unified Business Automation Platform",
    version="1.0.0",
    lifespan=lifespan
)

# Middleware
app.add_middleware(TrustedHostMiddleware, allowed_hosts=settings.ALLOWED_HOSTS)
app.add_middleware(LoggingMiddleware)
app.add_middleware(ErrorHandlingMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Routes
app.include_router(system_router, prefix="/api/v1/system", tags=["System"])
app.include_router(auth_router, prefix="/api/v1/auth", tags=["Authentication"])
app.include_router(rbac_router, prefix="/api/v1/rbac", tags=["AccessControl"])
app.include_router(dashboard_router, prefix="/api/v1/dashboard", tags=["Dashboard"])
app.include_router(talent_router, prefix="/api/v1/talent", tags=["TalentFlow"])
app.include_router(finance_router, prefix="/api/v1/finance", tags=["FinanceFlow"])
app.include_router(sales_router, prefix="/api/v1/sales", tags=["GrowthFlow"])
app.include_router(marketing_router, prefix="/api/v1/marketing", tags=["MarketFlow"])
app.include_router(purelens_router, prefix="/api/v1/purelens", tags=["PureLens"])
app.include_router(workflow_router, prefix="/api/v1/workflows", tags=["Workflows"])
app.include_router(omni_platform_router, prefix="/api/v1/omni", tags=["OmniPlatform"])
app.include_router(omni_custom_router, prefix="/api/v1/omni", tags=["OmniPlatform"])
app.include_router(process_intel_router, prefix="/api/v1/process-intelligence", tags=["ProcessIntelligence"])
app.include_router(integrations_bridge_router, prefix="/api/v1/integrations", tags=["Integrations"])
app.include_router(integrations_extras_router, prefix="/api/v1/integrations", tags=["Integrations"])
app.include_router(analytics_router, prefix="/api/v1/analytics", tags=["Analytics"])
app.include_router(analytics_oauth_router, prefix="/api/v1/analytics", tags=["Analytics"])
app.include_router(analytics_ml_router, prefix="/api/v1/analytics", tags=["AnalyticsML"])
app.include_router(executive_router, prefix="/api/v1/executive", tags=["Executive"])
app.include_router(executive_planning_router, prefix="/api/v1/executive", tags=["Executive"])
app.include_router(agents_router, prefix="/api/v1/agents", tags=["Agents"])


@app.get("/health")
async def health_check():
    """Health check endpoint"""
    return {
        "status": "healthy",
        "version": "1.0.0",
        "service": "omniflow-backend"
    }


@app.get("/")
async def root():
    """Root endpoint"""
    return {
        "message": "Welcome to OmniFlow API",
        "docs": "/docs",
        "health": "/health",
        "system": "/api/v1/system/status",
        "system_capabilities": "/api/v1/system/capabilities",
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "src.main:app",
        host="0.0.0.0",
        port=8000,
        reload=True,
        log_level="info"
    )
