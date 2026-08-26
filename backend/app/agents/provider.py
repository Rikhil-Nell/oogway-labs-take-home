"""Resolve effective LLM provider and model names."""

from __future__ import annotations

from app.core.config import LLMProvider, settings
from app.models.user import User


def _coerce_provider(value: LLMProvider | str) -> LLMProvider:
    if isinstance(value, LLMProvider):
        return value
    return LLMProvider(value)


def resolve_provider(user: User | None = None) -> LLMProvider:
    if user and user.preferred_llm_provider is not None:
        return _coerce_provider(user.preferred_llm_provider)
    return settings.LLM_PROVIDER


def model_for_provider(provider: LLMProvider) -> str:
    if provider == LLMProvider.anthropic:
        return settings.ANTHROPIC_MODEL
    return settings.LLM_MODEL


def provider_is_available(provider: LLMProvider) -> bool:
    if provider == LLMProvider.anthropic:
        return bool(settings.ANTHROPIC_API_KEY)
    return True


def list_provider_options() -> list[dict[str, str | bool]]:
    return [
        {
            "id": LLMProvider.llamacpp.value,
            "label": "Local AI",
            "model": settings.LLM_MODEL,
            "available": True,
        },
        {
            "id": LLMProvider.anthropic.value,
            "label": "Claude",
            "model": settings.ANTHROPIC_MODEL,
            "available": provider_is_available(LLMProvider.anthropic),
        },
    ]
