"""Protobuf wire encoding for ACP (alongside JSON for dual consumption)."""

from __future__ import annotations

import json

from src.agents.proto.acp_pb2 import Envelope
from src.agents.schemas import ACPStreamPayload


def payload_to_proto_bytes(p: ACPStreamPayload) -> bytes:
    e = Envelope()
    e.schema_version = p.schema_version
    e.msg_id = p.msg_id
    e.sender = p.sender
    e.receiver = p.receiver
    e.msg_type = p.msg_type
    e.content = p.content
    e.thought = p.thought
    e.ts = p.ts
    e.meta_json = json.dumps(p.meta, separators=(",", ":"), default=str)
    e.correlation_id = p.correlation_id
    e.thread_id = p.thread_id
    e.tenant_id = p.tenant_id
    return e.SerializeToString()


def proto_bytes_to_payload(data: bytes) -> ACPStreamPayload:
    e = Envelope()
    e.ParseFromString(data)
    meta: dict = {}
    if e.meta_json:
        try:
            meta = json.loads(e.meta_json)
        except json.JSONDecodeError:
            meta = {}
    return ACPStreamPayload(
        schema_version=e.schema_version,
        msg_id=e.msg_id,
        sender=e.sender,
        receiver=e.receiver,
        msg_type=e.msg_type,
        content=e.content,
        thought=e.thought,
        ts=e.ts,
        meta=meta,
        correlation_id=e.correlation_id,
        thread_id=e.thread_id,
        tenant_id=e.tenant_id,
    )
