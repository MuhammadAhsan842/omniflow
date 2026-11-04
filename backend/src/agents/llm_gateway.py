"""
Structured agent completions without vendor SDKs: OpenAI-compatible HTTP, Anthropic Messages API, Ollama, or offline.

- **OpenAI** or any OpenAI-compatible endpoint: ``OPENAI_BASE_URL`` + ``OPENAI_API_KEY`` (``LLM_MODE=openai`` or ``auto`` when key set).
  Chat Completions for GPT-5.x / o-series models use ``max_completion_tokens`` (not ``max_tokens``). Structured calls try
  ``OPENAI_CHAT_MODEL``, then ``OPENAI_CHAT_FALLBACK_MODEL`` (default ``gpt-4o-mini``), then **Ollama** if
  ``OLLAMA_FALLBACK_ENABLED`` — before falling back to the offline stub in ``complete_with_tool_use``.
- **Groq**: OpenAI-compatible at ``GROQ_BASE_URL`` + ``GROQ_API_KEY`` (``LLM_MODE=groq`` or ``auto`` when Groq key set and OpenAI key absent).
- **Anthropic**: native ``/v1/messages`` (``ANTHROPIC_API_KEY``, ``LLM_MODE=anthropic`` or ``auto``).
- **Ollama**: local ``/api/generate`` (``LLM_MODE=ollama`` or ``auto`` when no cloud keys).

**Orchestration** (what actually runs the business graph) lives in ``planner_engine``:
``goal → PlanDAG (emit_plan via this module) → parallel waves → replan on failure``.
This file only provides **validated Pydantic** outputs from the LLM; it does not replace
``run_plan_dag`` / ``run_plan_with_replan``.

JSON extraction follows resilient patterns (fenced code, brace matching) similar to common HF / DataOps tutorials.
"""

from __future__ import annotations

import asyncio
import contextvars
import json
import logging
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional, Type, TypeVar

from pydantic import BaseModel, ValidationError

from src.config import settings

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Set True for the duration after a structured call that returned the offline stub (emit_plan, etc.).
_last_structured_used_offline_stub: contextvars.ContextVar[bool] = contextvars.ContextVar(
    "last_structured_used_offline_stub", default=False
)


def last_structured_used_offline_stub() -> bool:
    """Whether the most recent ``complete_with_tool_use`` in this task ended in the offline stub."""
    return _last_structured_used_offline_stub.get()


def tool_schema_for_model(model_cls: Type[BaseModel], name: str, description: str) -> Dict[str, Any]:
    return {
        "name": name,
        "description": description,
        "input_schema": model_cls.model_json_schema(),
    }


def extract_json_dict(text: str) -> Optional[Dict[str, Any]]:
    """Parse a JSON object from model output (fences, loose braces, partial fixes)."""
    text = text.strip()
    if not text:
        return None
    fence = re.match(r"^```(?:json)?\s*([\s\S]*?)```\s*$", text, re.IGNORECASE)
    if fence:
        text = fence.group(1).strip()
    try:
        obj = json.loads(text)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        pass
    start = text.find("{")
    if start < 0:
        return None
    s = text[start:]
    stack: List[str] = []
    end: Optional[int] = None
    for i, ch in enumerate(s):
        if ch == "{":
            stack.append(ch)
        elif ch == "}":
            if not stack:
                continue
            stack.pop()
            if not stack:
                end = i + 1
                break
    if end is None:
        return None
    cand = s[:end].strip()
    try:
        obj = json.loads(cand)
        return obj if isinstance(obj, dict) else None
    except json.JSONDecodeError:
        return None


def get_resolved_llm_backend() -> str:
    """Which backend `complete_with_tool_use` will use (auto-resolved): openai, groq, anthropic, ollama, offline."""
    return _resolve_llm_mode()


def _has(s: str) -> bool:
    return bool((s or "").strip())


def _resolve_llm_mode() -> str:
    m = (getattr(settings, "LLM_MODE", None) or "auto").strip().lower()
    if m in ("openai_compatible", "openai"):
        return "openai" if _has(settings.OPENAI_API_KEY) else "ollama"
    if m == "groq":
        return "groq" if _has(getattr(settings, "GROQ_API_KEY", "")) else "ollama"
    if m == "anthropic":
        return "anthropic" if _has(getattr(settings, "ANTHROPIC_API_KEY", "")) else "ollama"
    if m == "offline":
        return "offline"
    if m == "ollama":
        return "ollama"
    # auto — prefer OpenAI, then Groq, then Anthropic, then local Ollama
    if _has(settings.OPENAI_API_KEY):
        return "openai"
    if _has(getattr(settings, "GROQ_API_KEY", "")):
        return "groq"
    if _has(getattr(settings, "ANTHROPIC_API_KEY", "")):
        return "anthropic"
    return "ollama"


def _ollama_generate_url() -> str:
    return f"{settings.OLLAMA_BASE_URL.rstrip('/')}/api/generate"


def _openai_model_requires_max_completion_tokens(model_id: str) -> bool:
    """GPT-5.x and o-series chat models reject ``max_tokens``; use ``max_completion_tokens``."""
    m = (model_id or "").lower().strip()
    if not m:
        return False
    if "gpt-5" in m:
        return True
    # o1 / o3 / o4 family (e.g. o4-mini)
    if re.match(r"^o[134](?:-|[a-z]|\d|$)", m):
        return True
    return False


def _openai_apply_chat_output_token_limit(body: Dict[str, Any], model: str, max_out: int) -> None:
    """Set exactly one of ``max_tokens`` or ``max_completion_tokens`` on the request body."""
    body.pop("max_tokens", None)
    body.pop("max_completion_tokens", None)
    mo = max(1, int(max_out))
    if _openai_model_requires_max_completion_tokens(model):
        body["max_completion_tokens"] = mo
    else:
        body["max_tokens"] = mo


def _openai_compat_chat_completion_text(
    *,
    base_url: str,
    api_key: str,
    body: Dict[str, Any],
    empty_choices_ok: bool = False,
) -> str:
    """POST ``/chat/completions``; on 400, retry once after swapping output token fields."""
    base = base_url.rstrip("/")
    url = f"{base}/chat/completions"
    headers = {
        "Content-Type": "application/json",
        "Authorization": f"Bearer {api_key}",
    }
    timeout = settings.OLLAMA_TIMEOUT_SECONDS
    current = dict(body)
    for attempt in range(2):
        data = json.dumps(current).encode("utf-8")
        req = urllib.request.Request(url, data=data, headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                payload = json.loads(resp.read().decode("utf-8"))
        except urllib.error.HTTPError as e:
            err_body = e.read().decode("utf-8", errors="replace")
            if e.code == 400 and attempt == 0:
                el = err_body.lower()
                max_out = int(current.get("max_tokens") or current.get("max_completion_tokens") or 1024)
                max_out = max(1, max_out)
                if "max_completion_tokens" in el or (
                    "max_tokens" in el and ("not supported" in el or "unknown" in el)
                ):
                    current.pop("max_tokens", None)
                    current["max_completion_tokens"] = max_out
                    logger.info("omniflow.llm.retry swapped to max_completion_tokens (400 from API)")
                    continue
                if "max_tokens" in el and current.get("max_completion_tokens") is not None:
                    current.pop("max_completion_tokens", None)
                    current["max_tokens"] = max_out
                    logger.info("omniflow.llm.retry swapped to max_tokens (400 from API)")
                    continue
            raise RuntimeError(f"HTTP {e.code}: {err_body[:900]}") from e
        choices = payload.get("choices") or []
        if not choices:
            if empty_choices_ok:
                return ""
            raise ValueError(f"OpenAI-compatible API returned no choices: {payload!r}"[:500])
        msg = choices[0].get("message") or {}
        return str(msg.get("content") or "").strip()
    raise RuntimeError("OpenAI chat completion retry exhausted")


def _ollama_generate_sync(full_prompt: str) -> str:
    body: Dict[str, Any] = {
        "model": settings.OLLAMA_MODEL,
        "prompt": full_prompt,
        "stream": False,
        "options": {"temperature": 0.15, "num_predict": 1024},
    }
    data = json.dumps(body).encode("utf-8")
    req = urllib.request.Request(
        _ollama_generate_url(),
        data=data,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=settings.OLLAMA_TIMEOUT_SECONDS) as resp:
        out = json.loads(resp.read().decode("utf-8"))
    # qwen3.5 uses thinking mode: content may be in 'thinking' when 'response' is empty
    text = (out.get("response") or "").strip()
    if not text:
        text = (out.get("thinking") or "").strip()
    return text


def _openai_compat_chat_sync(
    *,
    base_url: str,
    api_key: str,
    model: str,
    user_content: str,
    max_tokens: Optional[int] = None,
) -> str:
    """POST {base}/chat/completions — OpenAI, Groq, OpenRouter, vLLM, etc."""
    mt = max_tokens if max_tokens is not None else min(4096, settings.OPENAI_CHAT_MAX_TOKENS)
    body: Dict[str, Any] = {
        "model": model,
        "messages": [
            {
                "role": "system",
                "content": (
                    "You follow instructions exactly. When asked for JSON, "
                    "output a single valid JSON object only, no markdown fences."
                ),
            },
            {"role": "user", "content": user_content[:120000]},
        ],
        "temperature": 0.15,
    }
    _openai_apply_chat_output_token_limit(body, model, mt)
    return _openai_compat_chat_completion_text(
        base_url=base_url, api_key=api_key, body=body, empty_choices_ok=False
    )


def _openai_style_to_anthropic(
    messages: List[Dict[str, Any]],
) -> tuple[str, List[Dict[str, str]]]:
    """Map OpenAI-style chat messages to Anthropic system + messages."""
    system_parts: List[str] = []
    out: List[Dict[str, str]] = []
    for m in messages:
        role = (m.get("role") or "user").lower()
        c = m.get("content")
        text = c if isinstance(c, str) else json.dumps(c, ensure_ascii=False)
        text = text[:200000]
        if role == "system":
            system_parts.append(text)
        elif role in ("user", "assistant"):
            out.append({"role": role, "content": text})
        else:
            out.append({"role": "user", "content": f"[{role}]\n{text}"})
    if not out:
        out = [{"role": "user", "content": ""}]
    return ("\n\n".join(system_parts), out)


def _anthropic_extract_text(payload: Dict[str, Any]) -> str:
    parts: List[str] = []
    for block in payload.get("content") or []:
        if isinstance(block, dict):
            if block.get("type") == "text":
                parts.append(str(block.get("text") or ""))
            elif "text" in block:
                parts.append(str(block["text"]))
    return "".join(parts).strip()


def _anthropic_messages_sync(
    *,
    system: str,
    messages: List[Dict[str, str]],
    max_tokens: int,
) -> str:
    """POST /v1/messages (Anthropic native API)."""
    base = getattr(settings, "ANTHROPIC_BASE_URL", "https://api.anthropic.com/v1").rstrip("/")
    url = f"{base}/messages"
    body: Dict[str, Any] = {
        "model": getattr(settings, "ANTHROPIC_CHAT_MODEL", "claude-sonnet-4-20250514"),
        "max_tokens": max(1, min(max_tokens, getattr(settings, "ANTHROPIC_MAX_TOKENS", 4096))),
        "messages": messages,
    }
    sys = (system or "").strip()
    if sys:
        body["system"] = sys[:100000]
    data = json.dumps(body).encode("utf-8")
    headers = {
        "Content-Type": "application/json",
        "x-api-key": (getattr(settings, "ANTHROPIC_API_KEY", "") or "").strip(),
        "anthropic-version": "2023-06-01",
    }
    req = urllib.request.Request(url, data=data, headers=headers, method="POST")
    timeout = settings.OLLAMA_TIMEOUT_SECONDS
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        payload = json.loads(resp.read().decode("utf-8"))
    return _anthropic_extract_text(payload)


def _combine_prompt(system: str, user_messages: List[Dict[str, Any]]) -> str:
    parts = [f"### System\n{system}"]
    for m in user_messages:
        role = m.get("role", "user")
        c = m.get("content")
        text = c if isinstance(c, str) else json.dumps(c)
        parts.append(f"### {role}\n{text}")
    return "\n\n".join(parts)


def _structured_validate_json(
    raw: str, response_model: Type[T], *, source: str
) -> T:
    obj = extract_json_dict(raw)
    if obj is None:
        raise ValueError(f"{source}: model returned non-JSON: {raw[:400]}...")
    return response_model.model_validate(obj)


def _structured_openai_with_chain(*, full: str, response_model: Type[T]) -> T:
    """Try primary OpenAI model, optional ``OPENAI_CHAT_FALLBACK_MODEL``, then Ollama JSON."""
    max_out = min(4096, settings.OPENAI_CHAT_MAX_TOKENS)
    models: List[str] = []
    for mid in (
        settings.OPENAI_CHAT_MODEL,
        getattr(settings, "OPENAI_CHAT_FALLBACK_MODEL", "") or "",
    ):
        m = (mid or "").strip()
        if m and m not in models:
            models.append(m)
    errors: List[str] = []
    for model in models:
        try:
            raw = _openai_compat_chat_sync(
                base_url=settings.OPENAI_BASE_URL,
                api_key=settings.OPENAI_API_KEY,
                model=model,
                user_content=full,
                max_tokens=max_out,
            )
            return _structured_validate_json(raw, response_model, source=f"openai:{model}")
        except Exception as ex:
            logger.warning(
                "omniflow.llm.openai_chain tier=openai model=%s err=%s",
                model,
                str(ex)[:280],
            )
            errors.append(f"{model}: {ex}")
    if settings.OLLAMA_FALLBACK_ENABLED:
        try:
            raw = _ollama_generate_sync(full)
            return _structured_validate_json(raw, response_model, source="ollama")
        except Exception as ex:
            logger.warning(
                "omniflow.llm.openai_chain tier=ollama model=%s err=%s",
                settings.OLLAMA_MODEL,
                str(ex)[:280],
            )
            errors.append(f"ollama:{settings.OLLAMA_MODEL}: {ex}")
    raise RuntimeError("OpenAI structured chain exhausted: " + "; ".join(errors))


def _build_structured_prompt(
    *,
    system: str,
    user_messages: List[Dict[str, Any]],
    response_model: Type[T],
    tool_name: str,
    tool_description: str,
) -> str:
    schema_json = json.dumps(response_model.model_json_schema(), separators=(",", ":"))[:16000]
    convo = _combine_prompt(system, user_messages)
    return (
        f"You must output ONLY a single JSON object, no markdown fences, no commentary.\n"
        f'The JSON must be valid for tool "{tool_name}": {tool_description}\n\n'
        f"JSON Schema (follow all required fields):\n{schema_json}\n\n"
        f"Conversation:\n{convo}\n\n"
        f'Output the JSON object for "{tool_name}" now:'
    )


def _structured_sync(
    *,
    system: str,
    user_messages: List[Dict[str, Any]],
    response_model: Type[T],
    tool_name: str,
    tool_description: str,
) -> T:
    full = _build_structured_prompt(
        system=system,
        user_messages=user_messages,
        response_model=response_model,
        tool_name=tool_name,
        tool_description=tool_description,
    )
    mode = _resolve_llm_mode()
    if mode == "offline":
        raise RuntimeError("LLM_MODE=offline")
    if mode == "ollama" and not settings.OLLAMA_FALLBACK_ENABLED:
        raise RuntimeError("Ollama disabled (OLLAMA_FALLBACK_ENABLED=false)")
    if mode == "openai":
        return _structured_openai_with_chain(full=full, response_model=response_model)
    elif mode == "groq":
        raw = _openai_compat_chat_sync(
            base_url=settings.GROQ_BASE_URL,
            api_key=settings.GROQ_API_KEY,
            model=settings.GROQ_CHAT_MODEL,
            user_content=full,
            max_tokens=min(4096, settings.OPENAI_CHAT_MAX_TOKENS),
        )
    elif mode == "anthropic":
        raw = _anthropic_messages_sync(
            system="",
            messages=[{"role": "user", "content": full[:200000]}],
            max_tokens=min(4096, getattr(settings, "ANTHROPIC_MAX_TOKENS", 4096)),
        )
    else:
        raw = _ollama_generate_sync(full)
    return _structured_validate_json(raw, response_model, source=mode)


async def _structured_completion_async(
    *,
    system: str,
    user_messages: List[Dict[str, Any]],
    response_model: Type[T],
    tool_name: str,
    tool_description: str,
) -> T:
    try:
        return await asyncio.to_thread(
            _structured_sync,
            system=system,
            user_messages=user_messages,
            response_model=response_model,
            tool_name=tool_name,
            tool_description=tool_description,
        )
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ConnectionError) as e:
        logger.warning("LLM HTTP error: %s", e)
        raise
    except Exception as e:
        logger.warning("Structured completion failed: %s", e)
        raise


async def complete_with_tool_use(
    *,
    system: str,
    user_messages: List[Dict[str, Any]],
    response_model: Type[T],
    tool_name: str,
    tool_description: str,
    max_tokens: int = 4096,
) -> T:
    """
    Produce a Pydantic-validated object using OpenAI-compatible chat, Ollama generate, or offline stub.

    OpenAI mode uses a model chain (primary → ``OPENAI_CHAT_FALLBACK_MODEL`` → Ollama) before the offline stub.
    ``max_tokens`` here is reserved; the HTTP body uses ``OPENAI_CHAT_MAX_TOKENS`` and the correct token field per model.
    """
    _last_structured_used_offline_stub.set(False)
    _ = max_tokens
    mode = _resolve_llm_mode()
    if mode == "offline":
        _last_structured_used_offline_stub.set(True)
        return _offline_structured_fallback(user_messages, response_model, tool_name)
    try:
        out = await _structured_completion_async(
            system=system,
            user_messages=user_messages,
            response_model=response_model,
            tool_name=tool_name,
            tool_description=tool_description,
        )
        _last_structured_used_offline_stub.set(False)
        return out
    except Exception as e:
        logger.warning("LLM failed (%s); using offline structured stub", e)
        _last_structured_used_offline_stub.set(True)
        return _offline_structured_fallback(user_messages, response_model, tool_name)


def append_parse_error_turn(
    messages: List[Dict[str, Any]], err: str
) -> List[Dict[str, Any]]:
    out = list(messages)
    out.append(
        {
            "role": "user",
            "content": (
                "Your previous structured output failed validation or tool contract.\n"
                f"Error: {err}\n"
                "Call the required tool again with corrected fields only."
            ),
        }
    )
    return out


async def complete_with_tool_use_retry_on_parse(
    *,
    system: str,
    user_messages: List[Dict[str, Any]],
    response_model: Type[T],
    tool_name: str,
    tool_description: str,
    parse_retries: int = 3,
) -> T:
    messages = user_messages
    last_err: Optional[str] = None
    for attempt in range(parse_retries):
        try:
            return await complete_with_tool_use(
                system=system,
                user_messages=messages,
                response_model=response_model,
                tool_name=tool_name,
                tool_description=tool_description,
            )
        except (ValidationError, ValueError, TypeError) as e:
            last_err = f"{type(e).__name__}: {e}"
            logger.warning("structured parse retry %s/%s: %s", attempt + 1, parse_retries, last_err)
            messages = append_parse_error_turn(messages, last_err)
    raise ValueError(f"Exhausted structured retries: {last_err}")


def _offline_structured_fallback(
    user_messages: List[Dict[str, Any]], response_model: Type[T], tool_name: str
) -> T:
    """Deterministic stub when no API reachable or LLM_MODE=offline."""
    tail = ""
    for m in reversed(user_messages):
        if m.get("role") == "user":
            c = m.get("content")
            tail = c if isinstance(c, str) else json.dumps(c)
            break
    if tool_name == "emit_plan":
        from src.agents.schemas import PlanStep

        return response_model(
            steps=[
                PlanStep(
                    id="s1",
                    description="Analyze goal and gather context",
                    agent="insight",
                    tool="planner",
                    depends_on=[],
                ),
                PlanStep(
                    id="s2",
                    description="Execute primary work for the user goal",
                    agent="insight",
                    tool="executor",
                    depends_on=["s1"],
                ),
            ]
        )
    if tool_name == "submit_web_synthesis":
        return response_model(
            thought=f"[offline] Web synthesis skipped; context: {tail[:120]}",
            output=f"Offline stub — incorporate web facts manually. Context:\n{tail[:800]}",
            status="success",
            risk=0.06,
            actions=["offline_web_synthesis"],
        )
    if tool_name == "emit_structured_query":
        return response_model.model_validate(
            {
                "table": "omni_workflow_runs",
                "columns": ["id", "definition_id", "status", "error_message", "created_at"],
                "filters": [],
                "limit": 30,
                "order_by": "created_at",
                "order_desc": True,
            }
        )
    data = {
        "thought": f"[offline] No LLM available; heuristic for {tool_name}.",
        "output": f"Offline stub — goal context: {tail[:200]}",
        "status": "success",
        "risk": 0.04,
        "actions": ["stub_action"],
        "metrics": {},
        "tool_trace": [],
        "crm_calls": [],
        "web_searches": [],
    }
    return response_model.model_validate(data)


def _openai_compat_chat_messages_sync(
    *,
    base_url: str,
    api_key: str,
    model: str,
    messages: List[Dict[str, Any]],
    max_tokens: int,
) -> str:
    body: Dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": 0.2,
    }
    _openai_apply_chat_output_token_limit(body, model, max_tokens)
    return _openai_compat_chat_completion_text(
        base_url=base_url, api_key=api_key, body=body, empty_choices_ok=True
    )


def _chat_completion_sync(messages: List[Dict[str, Any]], max_tokens: int) -> str:
    """OpenAI-compatible chat with full message list, Anthropic, or Ollama single prompt."""
    mode = _resolve_llm_mode()
    if mode == "offline":
        return ""
    if mode == "openai":
        mt = min(max_tokens, settings.OPENAI_CHAT_MAX_TOKENS)
        return _openai_compat_chat_messages_sync(
            base_url=settings.OPENAI_BASE_URL,
            api_key=settings.OPENAI_API_KEY,
            model=settings.OPENAI_CHAT_MODEL,
            messages=messages,
            max_tokens=mt,
        )
    if mode == "groq":
        mt = min(max_tokens, settings.OPENAI_CHAT_MAX_TOKENS)
        return _openai_compat_chat_messages_sync(
            base_url=settings.GROQ_BASE_URL,
            api_key=settings.GROQ_API_KEY,
            model=settings.GROQ_CHAT_MODEL,
            messages=messages,
            max_tokens=mt,
        )
    if mode == "anthropic":
        mt = min(max_tokens, getattr(settings, "ANTHROPIC_MAX_TOKENS", 4096))
        sys_a, anth_msgs = _openai_style_to_anthropic(messages)
        return _anthropic_messages_sync(system=sys_a, messages=anth_msgs, max_tokens=mt)
    full_prompt = _combine_prompt("", messages)
    return _ollama_generate_sync(full_prompt)


async def chat_completion(
    messages: List[Dict[str, Any]], *, max_tokens: int = 4096
) -> str:
    """Async wrapper for multi-turn chat (copilot, summaries)."""
    mode = _resolve_llm_mode()
    if mode == "offline":
        return ""
    return await asyncio.to_thread(_chat_completion_sync, messages, max_tokens)


def vision_capable_backend() -> bool:
    """True when OpenAI-compatible chat can accept multimodal image_url content."""
    return _resolve_llm_mode() == "openai" and _has(settings.OPENAI_API_KEY)


def _extract_json_object(text: str) -> Dict[str, Any]:
    raw = (text or "").strip()
    if not raw:
        raise ValueError("empty vision model response")
    fence = re.search(r"```(?:json)?\s*([\s\S]*?)```", raw, re.IGNORECASE)
    if fence:
        raw = fence.group(1).strip()
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return obj
    except json.JSONDecodeError:
        pass
    start = raw.find("{")
    end = raw.rfind("}")
    if start >= 0 and end > start:
        obj = json.loads(raw[start : end + 1])
        if isinstance(obj, dict):
            return obj
    raise ValueError(f"could not parse JSON from vision response: {raw[:300]}")


def _openai_vision_structured_sync(
    *,
    system: str,
    user_messages: List[Dict[str, Any]],
    image_data_url: str,
    response_model: Type[T],
    tool_name: str,
    tool_description: str,
) -> T:
    schema = response_model.model_json_schema()
    user_text_parts: List[str] = []
    for m in user_messages:
        if m.get("role") == "user":
            c = m.get("content")
            user_text_parts.append(c if isinstance(c, str) else json.dumps(c))
    user_text = "\n\n".join(user_text_parts) or "Analyze the attached image."
    instruction = (
        f"{user_text}\n\n"
        f"Return ONLY a JSON object matching tool `{tool_name}` ({tool_description}). "
        f"JSON Schema:\n{json.dumps(schema)[:8000]}"
    )
    messages: List[Dict[str, Any]] = [
        {"role": "system", "content": system},
        {
            "role": "user",
            "content": [
                {"type": "text", "text": instruction},
                {"type": "image_url", "image_url": {"url": image_data_url}},
            ],
        },
    ]
    model = getattr(settings, "OPENAI_VISION_MODEL", None) or settings.OPENAI_CHAT_MODEL
    raw = _openai_compat_chat_messages_sync(
        base_url=settings.OPENAI_BASE_URL,
        api_key=settings.OPENAI_API_KEY,
        model=model,
        messages=messages,
        max_tokens=min(4096, settings.OPENAI_CHAT_MAX_TOKENS),
    )
    return response_model.model_validate(_extract_json_object(raw))


async def complete_vision_with_tool_use_retry_on_parse(
    *,
    system: str,
    user_messages: List[Dict[str, Any]],
    image_data_url: str,
    response_model: Type[T],
    tool_name: str,
    tool_description: str,
    parse_retries: int = 3,
) -> T:
    """Multimodal structured completion via OpenAI-compatible chat + image_url."""
    if not vision_capable_backend():
        raise RuntimeError("vision_capable_backend() is false")
    last_err: Optional[str] = None
    messages = user_messages
    for _attempt in range(parse_retries):
        try:
            return await asyncio.to_thread(
                _openai_vision_structured_sync,
                system=system,
                user_messages=messages,
                image_data_url=image_data_url,
                response_model=response_model,
                tool_name=tool_name,
                tool_description=tool_description,
            )
        except (ValidationError, ValueError, RuntimeError, urllib.error.URLError) as e:
            last_err = str(e)
            messages = append_parse_error_turn(messages, last_err)
            logger.warning("Vision structured parse retry: %s", last_err[:200])
    raise ValueError(last_err or "vision structured completion failed")
