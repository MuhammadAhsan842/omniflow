"""Kafka event producer for publishing events."""

import json
import logging
from datetime import datetime
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel

from src.config import settings

logger = logging.getLogger(__name__)

try:
    from aiokafka import AIOKafkaProducer
except ImportError:  # optional dependency for local dev / minimal installs
    AIOKafkaProducer = None  # type: ignore[misc, assignment]


class EventType(str, Enum):
    """Kafka event types."""

    # Agent events
    AGENT_DECISION = "omniflow.agent.decision"
    AGENT_ERROR = "omniflow.agent.error"

    # Workflow events
    WORKFLOW_STARTED = "omniflow.workflow.started"
    WORKFLOW_COMPLETED = "omniflow.workflow.completed"
    WORKFLOW_FAILED = "omniflow.workflow.failed"
    WORKFLOW_APPROVED = "omniflow.workflow.approved"
    WORKFLOW_REJECTED = "omniflow.workflow.rejected"
    SLA_BREACHED = "omniflow.workflow.sla_breached"
    WORKFLOW_ESCALATED = "omniflow.workflow.escalated"

    # Integration events
    INTEGRATION_SYNCED = "omniflow.integration.synced"
    INTEGRATION_ERROR = "omniflow.integration.error"

    # Audit events
    AUDIT_USER_LOGIN = "omniflow.audit.user_login"
    AUDIT_USER_CREATED = "omniflow.audit.user_created"
    AUDIT_ROLE_ASSIGNED = "omniflow.audit.role_assigned"
    AUDIT_PERMISSION_CHANGED = "omniflow.audit.permission_changed"


class EventPayload(BaseModel):
    """Base event payload."""

    event_type: EventType
    tenant_id: str
    user_id: Optional[str] = None
    timestamp: datetime
    data: dict[str, Any]
    trace_id: Optional[str] = None


class KafkaProducer:
    """Kafka event producer."""

    _instance: Optional[Any] = None

    @classmethod
    async def get_instance(cls) -> Any:
        """Get or create Kafka producer instance."""
        if AIOKafkaProducer is None:
            raise RuntimeError("aiokafka is not installed")
        if cls._instance is None:
            cls._instance = AIOKafkaProducer(
                bootstrap_servers=settings.KAFKA_BROKERS,
                value_serializer=lambda v: json.dumps(v).encode("utf-8"),
            )
            await cls._instance.start()
        return cls._instance

    @classmethod
    async def close(cls):
        """Close producer."""
        if cls._instance:
            await cls._instance.stop()
            cls._instance = None

    @classmethod
    async def publish_event(
        cls,
        event_type: EventType,
        tenant_id: str,
        data: dict[str, Any],
        user_id: Optional[str] = None,
        trace_id: Optional[str] = None,
    ):
        """
        Publish event to Kafka.

        Args:
            event_type: Type of event
            tenant_id: Tenant ID
            data: Event data
            user_id: User ID (optional)
            trace_id: Trace ID for request correlation (optional)
        """
        if AIOKafkaProducer is None:
            logger.debug("Kafka unavailable (aiokafka not installed); skip %s", event_type)
            return
        producer = await cls.get_instance()

        payload = EventPayload(
            event_type=event_type,
            tenant_id=tenant_id,
            user_id=user_id,
            timestamp=datetime.utcnow(),
            data=data,
            trace_id=trace_id,
        )

        # Determine topic name based on event type
        topic = event_type.value

        # Publish with tenant_id as partition key for ordering
        await producer.send_and_wait(
            topic,
            value=payload.dict(),
            key=tenant_id.encode("utf-8"),
        )


async def publish_event(
    event_type: EventType,
    tenant_id: str,
    data: dict[str, Any],
    user_id: Optional[str] = None,
    trace_id: Optional[str] = None,
):
    """Convenience function to publish event."""
    await KafkaProducer.publish_event(
        event_type=event_type,
        tenant_id=tenant_id,
        data=data,
        user_id=user_id,
        trace_id=trace_id,
    )
