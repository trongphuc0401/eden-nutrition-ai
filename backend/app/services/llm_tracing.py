"""LLM call tracing: latency, tokens and outcome of every model call.

Always writes one structured log line (`llm_call {...}`), which Render's log search can filter.
When LANGFUSE_PUBLIC_KEY / LANGFUSE_SECRET_KEY are set, the same call is also sent to Langfuse's ingestion API
in a background thread (prompt and output included, so you can inspect what the model saw), without adding a
dependency or slowing down the request.
"""
from __future__ import annotations

import base64
import json
import logging
import threading
import time
import uuid
from datetime import datetime, timezone
from typing import Any

import httpx

from app.config import settings

logger = logging.getLogger("llm")


def _langfuse_enabled() -> bool:
    return bool(settings.langfuse_public_key and settings.langfuse_secret_key)


def _send_to_langfuse(event: dict[str, Any]) -> None:
    token = base64.b64encode(f"{settings.langfuse_public_key}:{settings.langfuse_secret_key}".encode()).decode()
    try:
        httpx.post(
            f"{settings.langfuse_host.rstrip('/')}/api/public/ingestion",
            json={"batch": [event]},
            headers={"Authorization": f"Basic {token}"},
            timeout=5,
        )
    except httpx.HTTPError as error:
        logger.debug("langfuse ingestion failed: %s", type(error).__name__)


def trace_llm_call(
    *,
    provider: str,
    model: str,
    purpose: str,
    started: float,
    ok: bool,
    usage: dict[str, Any] | None = None,
    error: str | None = None,
    prompt: Any = None,
    output: str | None = None,
) -> None:
    latency_ms = round((time.monotonic() - started) * 1000)
    usage = usage or {}
    record = {
        "provider": provider,
        "model": model,
        "purpose": purpose,
        "latency_ms": latency_ms,
        "ok": ok,
        "error": error,
        "prompt_tokens": usage.get("prompt_tokens"),
        "completion_tokens": usage.get("completion_tokens"),
        "total_tokens": usage.get("total_tokens"),
    }
    logger.info("llm_call %s", json.dumps(record, ensure_ascii=False))
    if not _langfuse_enabled():
        return
    end = datetime.now(timezone.utc)
    start = datetime.fromtimestamp(end.timestamp() - latency_ms / 1000, tz=timezone.utc)
    event = {
        "id": uuid.uuid4().hex,
        "type": "generation-create",
        "timestamp": end.isoformat(),
        "body": {
            "id": uuid.uuid4().hex,
            "name": purpose,
            "model": model,
            "startTime": start.isoformat(),
            "endTime": end.isoformat(),
            "input": prompt,
            "output": output,
            "level": "DEFAULT" if ok else "ERROR",
            "statusMessage": error,
            "metadata": {"provider": provider, "env": settings.app_env},
            "usage": {
                "input": usage.get("prompt_tokens"),
                "output": usage.get("completion_tokens"),
                "total": usage.get("total_tokens"),
                "unit": "TOKENS",
            },
        },
    }
    threading.Thread(target=_send_to_langfuse, args=(event,), daemon=True).start()
