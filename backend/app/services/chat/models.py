"""Supported LLM models for chat and report generation.

Z.AI free models stay in FREE_CHAT_MODELS (used as fallback order for Z.AI calls).
OpenAI GPT-6 Luna and Sol are cost-optimized tiers that require OPENAI_API_KEY.
"""
from __future__ import annotations

from typing import Any

from app.config import settings

FREE_CHAT_MODELS: list[dict[str, Any]] = [
    {"id": "glm-4.7-flash", "label": "GLM-4.7 Flash", "description": "Mới nhất, trả lời tự nhiên nhất", "provider": "zai", "free": True},
    {"id": "glm-4.5-flash", "label": "GLM-4.5 Flash", "description": "Phản hồi nhanh, ổn định", "provider": "zai", "free": True},
]

OPENAI_CHAT_MODELS: list[dict[str, Any]] = [
    {"id": "gpt-6-luna", "label": "GPT-6 Luna", "description": "Nhanh, tiết kiệm cho hỏi đáp và công thức gọn", "provider": "openai", "free": False},
    {"id": "gpt-6-sol", "label": "GPT-6 Sol", "description": "Cân bằng hiệu năng, phù hợp tư vấn & công thức chi tiết", "provider": "openai", "free": False},
]

ALL_CHAT_MODELS: list[dict[str, Any]] = [*FREE_CHAT_MODELS, *OPENAI_CHAT_MODELS]
MODELS_BY_ID: dict[str, dict[str, Any]] = {model["id"]: model for model in ALL_CHAT_MODELS}
FREE_MODEL_IDS = {model["id"] for model in FREE_CHAT_MODELS}


def model_is_available(model_id: str) -> bool:
    spec = MODELS_BY_ID.get(model_id)
    if not spec:
        return False
    if spec["provider"] == "openai":
        return bool(settings.openai_api_key)
    return bool(settings.zai_api_key)


def list_chat_models(*, report: bool = False) -> list[dict[str, Any]]:
    """Return catalog entries with runtime availability for the frontend picker."""
    if report:
        ai_on = settings.report_recipe_mode.strip().lower() != "mock"
    else:
        ai_on = settings.chat_mode.strip().lower() != "template"
    return [{**model, "available": ai_on and model_is_available(model["id"])} for model in ALL_CHAT_MODELS]


def get_model_spec(model_id: str | None) -> dict[str, Any]:
    """Return the model entry for a known id, or the default model entry."""
    if model_id:
        normalized = model_id.strip().lower()
        if normalized in MODELS_BY_ID:
            return MODELS_BY_ID[normalized]
    return MODELS_BY_ID[default_chat_model()]


def llm_chat_enabled() -> bool:
    return settings.chat_mode.strip().lower() != "template" and bool(settings.zai_api_key or settings.openai_api_key)


def report_llm_enabled() -> bool:
    return settings.report_recipe_mode.strip().lower() != "mock" and bool(settings.zai_api_key or settings.openai_api_key)


def default_chat_model() -> str:
    configured = settings.zai_model.strip().lower()
    if configured in MODELS_BY_ID and model_is_available(configured):
        return configured
    if settings.zai_api_key or not settings.openai_api_key:
        return configured if configured in FREE_MODEL_IDS else FREE_CHAT_MODELS[0]["id"]
    openai_configured = settings.openai_model.strip().lower()
    return openai_configured if openai_configured in MODELS_BY_ID else OPENAI_CHAT_MODELS[0]["id"]


def default_report_model() -> str:
    mode = settings.report_recipe_mode.strip().lower()
    if mode == "openai":
        configured = settings.openai_model.strip().lower()
        return configured if configured in MODELS_BY_ID else OPENAI_CHAT_MODELS[0]["id"]
    return default_chat_model()


def resolve_chat_model(requested: str | None) -> str:
    """The requested model when it is in the allowed catalog, otherwise the default."""
    if requested and requested.strip().lower() in MODELS_BY_ID:
        return requested.strip().lower()
    return default_chat_model()
