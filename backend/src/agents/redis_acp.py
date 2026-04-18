"""ACP bus on Redis Streams with consumer groups and a dead-letter stream (JetStream-compatible layout)."""

from __future__ import annotations

import base64
import logging
import uuid
from typing import Any, Dict, List, Optional

import redis

from src.agents.schemas import ACPStreamPayload
from src.config import settings

logger = logging.getLogger(__name__)

_DLQ_SUFFIX = ":dlq"


def _redis_sync() -> Optional[redis.Redis]:
    if not settings.ACP_REDIS_ENABLED:
        return None
    try:
        return redis.Redis.from_url(settings.REDIS_URL, decode_responses=True)
    except Exception as e:
        logger.warning("Redis ACP unavailable: %s", e)
        return None


def stream_key_for_domain(domain: str) -> str:
    return f"{settings.ACP_STREAM_PREFIX}:{domain}"


def publish_acp_payload(payload: ACPStreamPayload, domain: str) -> Optional[str]:
    """
    XADD to domain stream. Payload is JSON (protobuf-ready: swap body for serialized bytes).
    Returns Redis message id or None if disabled / failed.
    """
    r = _redis_sync()
    if r is None:
        return None
    key = stream_key_for_domain(domain)
    body = payload.model_dump_json()
    fields: Dict[str, str] = {"payload": body, "encoding": "json+v1"}
    if settings.ACP_USE_PROTOBUF_PAYLOAD:
        from src.agents.acp_codec import payload_to_proto_bytes

        fields["pb_b64"] = base64.b64encode(payload_to_proto_bytes(payload)).decode("ascii")
        fields["encoding"] = "json+v1+pb"
    try:
        # Ensure consumer group exists (idempotent)
        try:
            r.xgroup_create(key, settings.ACP_CONSUMER_GROUP, id="0", mkstream=True)
        except redis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise
        mid = r.xadd(key, fields, maxlen=50_000, approximate=True)
        return mid
    except Exception as e:
        logger.exception("ACP publish failed → DLQ: %s", e)
        try:
            dlq = f"{settings.ACP_STREAM_PREFIX}{_DLQ_SUFFIX}"
            r.xadd(
                dlq,
                {
                    "payload": body,
                    "error": str(e)[:500],
                    "stream": key,
                    "id": str(uuid.uuid4()),
                },
                maxlen=20_000,
                approximate=True,
            )
        except Exception:
            logger.exception("DLQ write failed")
        return None


def read_group_batch(
    domain: str,
    consumer_name: str,
    count: int = 10,
    block_ms: int = 5000,
) -> List[Dict[str, Any]]:
    """Worker helper: XREADGROUP for independent processes."""
    r = _redis_sync()
    if r is None:
        return []
    key = stream_key_for_domain(domain)
    try:
        try:
            r.xgroup_create(key, settings.ACP_CONSUMER_GROUP, id="0", mkstream=True)
        except redis.ResponseError as e:
            if "BUSYGROUP" not in str(e):
                raise
        resp = r.xreadgroup(
            settings.ACP_CONSUMER_GROUP,
            consumer_name,
            {key: ">"},
            count=count,
            block=block_ms,
        )
        out: List[Dict[str, Any]] = []
        for _sk, messages in resp or []:
            for msg_id, fields in messages:
                raw = fields.get("payload") or "{}"
                try:
                    if fields.get("encoding", "").endswith("+pb") and fields.get("pb_b64"):
                        from src.agents.acp_codec import proto_bytes_to_payload

                        model = proto_bytes_to_payload(base64.b64decode(fields["pb_b64"]))
                    else:
                        model = ACPStreamPayload.model_validate_json(raw)
                    out.append({"redis_id": msg_id, "payload": model, "fields": fields})
                except Exception as ve:
                    dlq = f"{settings.ACP_STREAM_PREFIX}{_DLQ_SUFFIX}"
                    r.xadd(
                        dlq,
                        {
                            "payload": raw[:8000],
                            "error": f"validate:{ve}",
                            "source_id": msg_id,
                        },
                        maxlen=20_000,
                        approximate=True,
                    )
                    r.xack(key, settings.ACP_CONSUMER_GROUP, msg_id)
        return out
    except Exception as e:
        logger.warning("read_group_batch: %s", e)
        return []


def ack_messages(domain: str, redis_ids: List[str]) -> None:
    r = _redis_sync()
    if r is None or not redis_ids:
        return
    key = stream_key_for_domain(domain)
    try:
        r.xack(key, settings.ACP_CONSUMER_GROUP, *redis_ids)
    except Exception as e:
        logger.warning("ack failed: %s", e)
