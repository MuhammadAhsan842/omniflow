"""Kafka event consumer for processing events."""

import asyncio
import json
import logging
from typing import Any, Callable, Optional

from aiokafka import AIOKafkaConsumer

from src.config import settings
from src.events.producer import EventPayload, EventType

logger = logging.getLogger(__name__)


class EventHandler:
    """Base event handler."""

    async def handle(self, payload: EventPayload):
        """Handle event payload."""
        raise NotImplementedError


class AuditEventHandler(EventHandler):
    """Handler for audit events."""

    async def handle(self, payload: EventPayload):
        """Store audit event."""
        logger.info(
            f"Audit event: {payload.event_type} for tenant {payload.tenant_id}",
            extra={"data": payload.data},
        )
        # TODO: Store in audit log table


class WorkflowEventHandler(EventHandler):
    """Handler for workflow events."""

    async def handle(self, payload: EventPayload):
        """Process workflow events."""
        logger.info(
            f"Workflow event: {payload.event_type} for tenant {payload.tenant_id}",
            extra={"data": payload.data},
        )
        # TODO: Update workflow status in database


class IntegrationEventHandler(EventHandler):
    """Handler for integration events."""

    async def handle(self, payload: EventPayload):
        """Process integration events."""
        logger.info(
            f"Integration event: {payload.event_type} for tenant {payload.tenant_id}",
            extra={"data": payload.data},
        )
        # TODO: Log integration sync results


class AgentEventHandler(EventHandler):
    """Handler for agent events."""

    async def handle(self, payload: EventPayload):
        """Process agent events."""
        logger.info(
            f"Agent event: {payload.event_type} for tenant {payload.tenant_id}",
            extra={"data": payload.data},
        )
        # TODO: Log agent decisions, store metrics


HANDLERS: dict[EventType, EventHandler] = {
    EventType.AUDIT_USER_LOGIN: AuditEventHandler(),
    EventType.AUDIT_USER_CREATED: AuditEventHandler(),
    EventType.AUDIT_ROLE_ASSIGNED: AuditEventHandler(),
    EventType.AUDIT_PERMISSION_CHANGED: AuditEventHandler(),
    EventType.WORKFLOW_STARTED: WorkflowEventHandler(),
    EventType.WORKFLOW_COMPLETED: WorkflowEventHandler(),
    EventType.WORKFLOW_FAILED: WorkflowEventHandler(),
    EventType.WORKFLOW_APPROVED: WorkflowEventHandler(),
    EventType.WORKFLOW_REJECTED: WorkflowEventHandler(),
    EventType.INTEGRATION_SYNCED: IntegrationEventHandler(),
    EventType.INTEGRATION_ERROR: IntegrationEventHandler(),
    EventType.AGENT_DECISION: AgentEventHandler(),
    EventType.AGENT_ERROR: AgentEventHandler(),
}


class KafkaConsumer:
    """Kafka event consumer."""

    def __init__(self, topics: list[str], group_id: str):
        """
        Initialize consumer.

        Args:
            topics: Kafka topics to subscribe to
            group_id: Consumer group ID
        """
        self.topics = topics
        self.group_id = group_id
        self.consumer = None

    async def start(self):
        """Start consuming events."""
        self.consumer = AIOKafkaConsumer(
            *self.topics,
            bootstrap_servers=settings.KAFKA_BROKERS,
            group_id=self.group_id,
            value_deserializer=lambda m: json.loads(m.decode("utf-8")),
            auto_offset_reset="earliest",
        )
        await self.consumer.start()
        logger.info(f"Kafka consumer started for topics: {self.topics}")

    async def stop(self):
        """Stop consuming events."""
        if self.consumer:
            await self.consumer.stop()
            logger.info("Kafka consumer stopped")

    async def process_events(self):
        """Process incoming events."""
        try:
            async for message in self.consumer:
                try:
                    payload_dict = message.value
                    payload = EventPayload(**payload_dict)

                    # Get handler for event type
                    handler = HANDLERS.get(payload.event_type)
                    if handler:
                        await handler.handle(payload)
                    else:
                        logger.warning(f"No handler for event type: {payload.event_type}")
                except Exception as e:
                    logger.error(f"Error processing event: {e}", exc_info=True)
        except asyncio.CancelledError:
            logger.info("Event processing cancelled")


async def create_consumer(topics: list[str], group_id: str = "omniflow"):
    """Create and start Kafka consumer."""
    consumer = KafkaConsumer(topics, group_id)
    await consumer.start()
    return consumer


async def run_consumer():
    """Run event consumer (for command-line execution)."""
    topics = [
        "omniflow.agent.decision",
        "omniflow.workflow.started",
        "omniflow.integration.synced",
        "omniflow.audit.user_login",
    ]
    consumer = await create_consumer(topics)
    await consumer.process_events()
