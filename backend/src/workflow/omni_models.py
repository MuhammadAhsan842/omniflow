"""Versioned control-flow workflows, runs, SLA, comments, entity links, lineage (Omni platform layer)."""

from __future__ import annotations

import uuid
from sqlalchemy import JSON, Boolean, Column, DateTime, Float, ForeignKey, Integer, String, Text, UniqueConstraint, func

from src.db.base import Base, TenantMixin, TimestampMixin


class OmniWorkflowDefinition(Base, TenantMixin, TimestampMixin):
    """Immutable version of a workflow graph (rollback = activate another version)."""

    __tablename__ = "omni_workflow_definitions"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    slug = Column(String(128), nullable=False, index=True)
    version = Column(Integer, nullable=False, default=1)
    parent_version_id = Column(String(36), ForeignKey("omni_workflow_definitions.id"), nullable=True)
    dsl_json = Column(JSON, nullable=False)
    changelog = Column(Text, nullable=True)
    is_active = Column(Boolean, nullable=False, default=False)
    created_by = Column(String(36), nullable=True)


class OmniWorkflowRun(Base, TenantMixin, TimestampMixin):
    """Execution of a definition version."""

    __tablename__ = "omni_workflow_runs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    definition_id = Column(String(36), ForeignKey("omni_workflow_definitions.id"), nullable=False, index=True)
    status = Column(String(32), nullable=False, default="running", index=True)
    input_json = Column(JSON, nullable=True)
    state_json = Column(JSON, nullable=True)
    trace_json = Column(JSON, nullable=True)
    error_message = Column(Text, nullable=True)
    started_by = Column(String(36), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)


class OmniSLAEvent(Base, TenantMixin, TimestampMixin):
    """SLA breach or escalation record."""

    __tablename__ = "omni_sla_events"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String(36), ForeignKey("omni_workflow_runs.id"), nullable=False, index=True)
    node_id = Column(String(128), nullable=False)
    deadline_at = Column(DateTime(timezone=True), nullable=True)
    breached_at = Column(DateTime(timezone=True), nullable=True)
    escalation_target = Column(String(256), nullable=True)
    payload_json = Column(JSON, nullable=True)


class OmniCommentThread(Base, TenantMixin, TimestampMixin):
    """In-context comment thread on run / definition / external record."""

    __tablename__ = "omni_comment_threads"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    context_type = Column(String(64), nullable=False, index=True)
    context_id = Column(String(128), nullable=False, index=True)
    title = Column(String(512), nullable=True)


class OmniComment(Base, TenantMixin, TimestampMixin):
    """Single comment with optional @mention user ids."""

    __tablename__ = "omni_comments"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    thread_id = Column(String(36), ForeignKey("omni_comment_threads.id"), nullable=False, index=True)
    author_id = Column(String(36), nullable=False)
    body = Column(Text, nullable=False)
    mention_user_ids = Column(JSON, nullable=True)
    urgency = Column(String(32), nullable=False, default="normal")


class OmniEntityLink(Base, TenantMixin, TimestampMixin):
    """Cross-system entity link (hire → SFDC, QBO, BambooHR, ticket)."""

    __tablename__ = "omni_entity_links"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    canonical_type = Column(String(64), nullable=False, index=True)
    canonical_id = Column(String(128), nullable=False, index=True)
    system = Column(String(64), nullable=False, index=True)
    external_type = Column(String(64), nullable=False)
    external_id = Column(String(256), nullable=False)
    meta_json = Column(JSON, nullable=True)


class OmniLineageEdge(Base, TenantMixin, TimestampMixin):
    """Data lineage: field or record touched in a run."""

    __tablename__ = "omni_lineage_edges"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    run_id = Column(String(36), ForeignKey("omni_workflow_runs.id"), nullable=True, index=True)
    source_system = Column(String(64), nullable=False)
    source_ref = Column(String(512), nullable=False)
    target_system = Column(String(64), nullable=False)
    target_ref = Column(String(512), nullable=False)
    transform = Column(String(128), nullable=True)
    actor_id = Column(String(36), nullable=True)


class OmniBIReportDefinition(Base, TenantMixin, TimestampMixin):
    """Saved BI view: metrics, dimensions, filters (JSON spec for builder UI)."""

    __tablename__ = "omni_bi_reports"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(256), nullable=False)
    description = Column(Text, nullable=True)
    spec_json = Column(JSON, nullable=False)
    is_active = Column(Boolean, nullable=False, default=True)
    created_by = Column(String(36), nullable=True)


class OmniReportSchedule(Base, TenantMixin, TimestampMixin):
    """Scheduled report export (PDF/CSV) — worker ticks update last_fired_at + dispatch logs."""

    __tablename__ = "omni_report_schedules"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(256), nullable=False)
    cron = Column(String(64), nullable=False, default="0 9 * * 1")
    format = Column(String(16), nullable=False, default="csv")
    recipients = Column(JSON, nullable=True)
    definition_json = Column(JSON, nullable=True)
    enabled = Column(Boolean, nullable=False, default=True)
    last_fired_at = Column(DateTime(timezone=True), nullable=True)


class OmniReportDispatchLog(Base, TenantMixin):
    """Audit trail for schedule worker ticks (export delivery via webhook TBD)."""

    __tablename__ = "omni_report_dispatch_logs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    schedule_id = Column(String(36), nullable=True, index=True)
    status = Column(String(32), nullable=False)
    detail = Column(Text, nullable=True)
    payload_json = Column(JSON, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now())


class OmniNotificationPref(Base, TenantMixin, TimestampMixin):
    """Smart notification routing stub (urgency tiers)."""

    __tablename__ = "omni_notification_prefs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), nullable=False, index=True)
    channel = Column(String(32), nullable=False, default="in_app")
    min_urgency = Column(String(32), nullable=False, default="low")
    digest_hours = Column(Integer, nullable=False, default=24)


class OmniOKR(Base, TenantMixin, TimestampMixin):
    """Rolling OKRs per tenant (key results as JSON list)."""

    __tablename__ = "omni_okrs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    period_label = Column(String(64), nullable=False, index=True)
    title = Column(String(512), nullable=False)
    key_results_json = Column(JSON, nullable=False)
    status = Column(String(32), nullable=False, default="draft")
    owner_user_id = Column(String(36), nullable=True)


class OmniCustomRecord(Base, TenantMixin, TimestampMixin):
    """Lightweight document store + custom objects (JSON payload)."""

    __tablename__ = "omni_custom_records"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    record_kind = Column(String(32), nullable=False, index=True)
    name = Column(String(256), nullable=False, index=True)
    payload_json = Column(JSON, nullable=False)
    content_preview = Column(Text, nullable=True)


class OmniFieldMapping(Base, TenantMixin, TimestampMixin):
    """No-code field mapping specs between systems."""

    __tablename__ = "omni_field_mappings"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(256), nullable=False)
    source_system = Column(String(64), nullable=False, index=True)
    target_system = Column(String(64), nullable=False, index=True)
    entity_type = Column(String(128), nullable=False)
    rules_json = Column(JSON, nullable=False)


class OmniSyncJob(Base, TenantMixin, TimestampMixin):
    """Bi-directional / integration sync job queue (worker consumes later)."""

    __tablename__ = "omni_sync_jobs"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    integration_key = Column(String(64), nullable=False, index=True)
    direction = Column(String(16), nullable=False)
    status = Column(String(32), nullable=False, default="queued")
    detail = Column(Text, nullable=True)
    payload_json = Column(JSON, nullable=True)


class OmniInAppNotification(Base, TenantMixin, TimestampMixin):
    """Inbox row for @mentions and system events."""

    __tablename__ = "omni_in_app_notifications"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), nullable=False, index=True)
    kind = Column(String(32), nullable=False, index=True)
    title = Column(String(512), nullable=False)
    body = Column(Text, nullable=False)
    read_at = Column(DateTime(timezone=True), nullable=True)
    ref_json = Column(JSON, nullable=True)


class OmniOAuthToken(Base, TenantMixin, TimestampMixin):
    """Stored OAuth tokens for Sheets / Excel push (encrypt at rest in production)."""

    __tablename__ = "omni_oauth_tokens"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), nullable=False, index=True)
    provider = Column(String(64), nullable=False, index=True)
    access_token = Column(Text, nullable=False)
    refresh_token = Column(Text, nullable=True)
    expires_at = Column(DateTime(timezone=True), nullable=True)
    meta_json = Column(JSON, nullable=True)


class OmniUserDeliveryPrefs(Base, TenantMixin, TimestampMixin):
    """Per-user channels for @mention delivery beyond in-app inbox."""

    __tablename__ = "omni_user_delivery_prefs"
    __table_args__ = (UniqueConstraint("tenant_id", "user_id", name="uq_omni_delivery_prefs_tenant_user"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    user_id = Column(String(36), nullable=False, index=True)
    email_mentions_enabled = Column(Boolean, nullable=False, default=True)
    sms_e164 = Column(String(32), nullable=True)
    push_webhook_url = Column(Text, nullable=True)


class OmniMLFeatureObservation(Base, TenantMixin, TimestampMixin):
    """Feature-store rows for sklearn training (tenant-scoped)."""

    __tablename__ = "omni_ml_feature_observations"

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    entity_key = Column(String(256), nullable=False, index=True)
    features_json = Column(JSON, nullable=False)
    label_binary = Column(Integer, nullable=True)
    label_float = Column(Float, nullable=True)


class OmniMLTrainedModel(Base, TenantMixin, TimestampMixin):
    """Pickled sklearn estimator + metadata."""

    __tablename__ = "omni_ml_trained_models"
    __table_args__ = (UniqueConstraint("tenant_id", "name", name="uq_omni_ml_model_tenant_name"),)

    id = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    name = Column(String(128), nullable=False, index=True)
    task = Column(String(32), nullable=False)
    feature_keys_json = Column(JSON, nullable=False)
    sklearn_pickled_b64 = Column(Text, nullable=False)
    metrics_json = Column(JSON, nullable=True)


OMNI_TABLES = [t.__table__ for t in (
    OmniWorkflowDefinition,
    OmniWorkflowRun,
    OmniSLAEvent,
    OmniCommentThread,
    OmniComment,
    OmniEntityLink,
    OmniLineageEdge,
    OmniBIReportDefinition,
    OmniReportSchedule,
    OmniReportDispatchLog,
    OmniNotificationPref,
    OmniOKR,
    OmniCustomRecord,
    OmniFieldMapping,
    OmniSyncJob,
    OmniInAppNotification,
    OmniOAuthToken,
    OmniUserDeliveryPrefs,
    OmniMLFeatureObservation,
    OmniMLTrainedModel,
)]


async def ensure_omni_tables(engine) -> None:
    async with engine.begin() as conn:
        await conn.run_sync(lambda sync_conn: Base.metadata.create_all(sync_conn, tables=OMNI_TABLES))
