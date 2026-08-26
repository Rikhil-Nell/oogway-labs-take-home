from app.agents.provider import (
    list_provider_options,
    model_for_provider,
    provider_is_available,
    resolve_provider,
)
from app.core.config import LLMProvider, settings
from app.models.user import User


def test_resolve_provider_defaults_to_settings():
    assert resolve_provider(None) == settings.LLM_PROVIDER
    assert resolve_provider(User(username="a", password_hash="x")) == settings.LLM_PROVIDER


def test_resolve_provider_honors_user_preference():
    user = User(
        username="a",
        password_hash="x",
        preferred_llm_provider=LLMProvider.anthropic,
    )
    assert resolve_provider(user) == LLMProvider.anthropic


def test_resolve_provider_coerces_db_string():
    user = User(
        username="b",
        password_hash="x",
        preferred_llm_provider="anthropic",  # type: ignore[arg-type]
    )
    assert resolve_provider(user) == LLMProvider.anthropic


def test_model_for_provider():
    assert model_for_provider(LLMProvider.llamacpp) == settings.LLM_MODEL
    assert model_for_provider(LLMProvider.anthropic) == settings.ANTHROPIC_MODEL


def test_provider_is_available_without_anthropic_key(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "")
    assert provider_is_available(LLMProvider.llamacpp) is True
    assert provider_is_available(LLMProvider.anthropic) is False


def test_provider_is_available_with_anthropic_key(monkeypatch):
    monkeypatch.setattr(settings, "ANTHROPIC_API_KEY", "sk-test")
    assert provider_is_available(LLMProvider.anthropic) is True


def test_list_provider_options_labels():
    options = list_provider_options()
    assert len(options) == 2
    llamacpp = next(item for item in options if item["id"] == "llamacpp")
    anthropic = next(item for item in options if item["id"] == "anthropic")
    assert llamacpp["label"] == "Local AI"
    assert llamacpp["available"] is True
    assert anthropic["label"] == "Claude"
    assert anthropic["model"] == settings.ANTHROPIC_MODEL
