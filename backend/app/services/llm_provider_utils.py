"""Shared OpenAI-compatible request helpers for Z.AI and OpenAI providers."""
from __future__ import annotations

from typing import Any

from app.config import settings


def provider_connection(provider: str) -> tuple[str, str | None]:
    """Return (base_url, api_key) for the given LLM provider."""
    if provider == "openai":
        return settings.openai_base_url.rstrip("/"), settings.openai_api_key
    return settings.zai_base_url.rstrip("/"), settings.zai_api_key


def build_chat_completion_payload(
    provider: str,
    model: str,
    messages: list[dict[str, Any]],
    *,
    stream: bool = False,
    temperature: float = 0.3,
    response_format: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Build a Chat Completions request body tailored to the target provider."""
    payload: dict[str, Any] = {
        "model": model,
        "messages": messages,
        "temperature": temperature,
    }
    if stream:
        payload["stream"] = True
    if response_format is not None:
        payload["response_format"] = response_format
    if provider == "openai":
        # GPT-6 Luna/Sol accept temperature cleanly when reasoning_effort is "none"; never send Z.AI's "thinking".
        payload["reasoning_effort"] = "none"
    else:
        payload["thinking"] = {"type": "disabled"}
    return payload
