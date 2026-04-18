"""Embeddings: Ollama by default; OpenAI when OPENAI_EMBEDDING_ENABLED and API key are set."""

from __future__ import annotations

import asyncio
import json
import logging
import urllib.error
import urllib.request
from typing import List, Optional

from src.config import settings

logger = logging.getLogger(__name__)


def _ollama_embed_url() -> str:
    return f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/embeddings"


def _ollama_embed_sync(text: str) -> Optional[List[float]]:
    if not settings.OLLAMA_FALLBACK_ENABLED or not text.strip():
        return None
    payloads = [
        {"model": settings.OLLAMA_EMBEDDING_MODEL, "prompt": text[:8000]},
        {"model": settings.OLLAMA_EMBEDDING_MODEL, "input": text[:8000]},
    ]
    for pl in payloads:
        try:
            body = json.dumps(pl).encode("utf-8")
            req = urllib.request.Request(
                _ollama_embed_url(),
                data=body,
                headers={"Content-Type": "application/json"},
                method="POST",
            )
            with urllib.request.urlopen(
                req, timeout=min(settings.OLLAMA_TIMEOUT_SECONDS, 90)
            ) as resp:
                data = json.loads(resp.read().decode("utf-8"))
            emb = data.get("embedding")
            if isinstance(emb, list):
                return [float(x) for x in emb]
        except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError, TypeError) as e:
            logger.debug("Ollama embedding attempt: %s", e)
    logger.warning("Ollama embedding failed for model %s", settings.OLLAMA_EMBEDDING_MODEL)
    return None


def _openai_embed_sync(text: str) -> Optional[List[float]]:
    if not settings.OPENAI_API_KEY or not text.strip():
        return None
    url = "https://api.openai.com/v1/embeddings"
    body = json.dumps(
        {"model": settings.OPENAI_EMBEDDING_MODEL, "input": text[:8000]}
    ).encode("utf-8")
    req = urllib.request.Request(
        url,
        data=body,
        headers={
            "Authorization": f"Bearer {settings.OPENAI_API_KEY}",
            "Content-Type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        return data["data"][0]["embedding"]
    except (urllib.error.URLError, urllib.error.HTTPError, KeyError, json.JSONDecodeError) as e:
        logger.warning("OpenAI embedding failed: %s", e)
        return None


def _embed_sync(text: str) -> Optional[List[float]]:
    if settings.OPENAI_EMBEDDING_ENABLED and settings.OPENAI_API_KEY:
        out = _openai_embed_sync(text)
        if out is not None:
            return out
    return _ollama_embed_sync(text)


async def embed_summary(text: str) -> Optional[List[float]]:
    return await asyncio.to_thread(_embed_sync, text)
