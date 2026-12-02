"""HTTP transport for OpenAI-compatible chat completions (Z.AI, OpenAI) on httpx.

- Chat streams with a shared `httpx.AsyncClient`: a 45-60 s answer waits on the event loop instead of holding
  one of the server's worker threads.
- The report worker uses the pooled sync client (it already runs in its own thread / process).
- Every call is traced (provider, model, purpose, latency, tokens, outcome) through `app.services.llm_tracing`.
"""
from __future__ import annotations

import json
import time
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.config import settings
from app.services.llm_tracing import trace_llm_call


class LLMHTTPError(Exception):
    def __init__(self, status_code: int | None, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


_sync_client: httpx.Client | None = None
_async_client: httpx.AsyncClient | None = None
LIMITS = httpx.Limits(max_connections=50, max_keepalive_connections=10)


def _timeout(seconds: float | None) -> httpx.Timeout:
    total = seconds or settings.llm_http_timeout_seconds
    return httpx.Timeout(total, connect=min(10.0, total))


def sync_client() -> httpx.Client:
    global _sync_client
    if _sync_client is None:
        _sync_client = httpx.Client(limits=LIMITS)
    return _sync_client


def async_client() -> httpx.AsyncClient:
    global _async_client
    if _async_client is None:
        _async_client = httpx.AsyncClient(limits=LIMITS)
    return _async_client


async def close_clients() -> None:
    global _sync_client, _async_client
    if _async_client is not None:
        await _async_client.aclose()
        _async_client = None
    if _sync_client is not None:
        _sync_client.close()
        _sync_client = None


def _headers(api_key: str) -> dict[str, str]:
    return {"Content-Type": "application/json", "Authorization": f"Bearer {api_key}"}


def post_chat_completion(
    *, base_url: str, api_key: str, payload: dict[str, Any], provider: str, purpose: str, timeout: float | None = None,
) -> dict[str, Any]:
    """Non-streaming completion. Returns the decoded body; raises LLMHTTPError on HTTP or transport errors."""
    started = time.monotonic()
    model = payload.get("model", "")
    try:
        response = sync_client().post(
            f"{base_url}/chat/completions", json=payload, headers=_headers(api_key), timeout=_timeout(timeout)
        )
    except httpx.HTTPError as error:
        trace_llm_call(provider=provider, model=model, purpose=purpose, started=started, ok=False, error=type(error).__name__)
        raise LLMHTTPError(None, type(error).__name__) from error
    if response.status_code >= 400:
        trace_llm_call(provider=provider, model=model, purpose=purpose, started=started, ok=False, error=f"HTTP {response.status_code}")
        raise LLMHTTPError(response.status_code, f"HTTP {response.status_code}")
    try:
        body = response.json()
    except ValueError as error:
        trace_llm_call(provider=provider, model=model, purpose=purpose, started=started, ok=False, error="invalid_json")
        raise LLMHTTPError(response.status_code, "invalid JSON body") from error
    trace_llm_call(provider=provider, model=model, purpose=purpose, started=started, ok=True, usage=body.get("usage"),
                   prompt=payload.get("messages"), output=_first_content(body))
    return body


def _first_content(body: dict[str, Any]) -> str | None:
    try:
        return body["choices"][0]["message"]["content"]
    except (KeyError, IndexError, TypeError):
        return None


async def stream_chat_completion(
    *, base_url: str, api_key: str, payload: dict[str, Any], provider: str, purpose: str, timeout: float | None = None,
) -> AsyncIterator[str]:
    """Yield text deltas from an SSE chat completion stream."""
    started = time.monotonic()
    model = payload.get("model", "")
    deadline = started + (timeout or settings.llm_http_timeout_seconds)
    parts: list[str] = []
    usage: dict[str, Any] | None = None
    try:
        async with async_client().stream(
            "POST", f"{base_url}/chat/completions", json=payload, headers=_headers(api_key), timeout=_timeout(timeout)
        ) as response:
            if response.status_code >= 400:
                raise LLMHTTPError(response.status_code, f"HTTP {response.status_code}")
            async for line in response.aiter_lines():
                if time.monotonic() > deadline:
                    raise LLMHTTPError(None, "stream exceeded timeout")
                line = line.strip()
                if not line.startswith("data:"):
                    continue
                data = line[5:].strip()
                if data == "[DONE]":
                    break
                try:
                    chunk = json.loads(data)
                except ValueError:
                    continue
                usage = chunk.get("usage") or usage
                choices = chunk.get("choices") or []
                delta = (choices[0].get("delta") or {}).get("content") if choices else None
                if delta:
                    parts.append(delta)
                    yield delta
    except httpx.HTTPError as error:
        trace_llm_call(provider=provider, model=model, purpose=purpose, started=started, ok=False, error=type(error).__name__)
        raise LLMHTTPError(None, type(error).__name__) from error
    except LLMHTTPError as error:
        trace_llm_call(provider=provider, model=model, purpose=purpose, started=started, ok=False, error=str(error))
        raise
    trace_llm_call(provider=provider, model=model, purpose=purpose, started=started, ok=True, usage=usage,
                   prompt=payload.get("messages"), output="".join(parts))
