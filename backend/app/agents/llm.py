"""Streaming LLM adapters for local llama.cpp and Anthropic Messages API."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator

import httpx

from app.core.config import LLMProvider, settings

ANTHROPIC_MESSAGES_URL = "https://api.anthropic.com/v1/messages"
ANTHROPIC_VERSION = "2023-06-01"


class LLMUnavailableError(RuntimeError):
    """Raised when the configured model provider cannot serve a request."""


async def _stream_llamacpp(
    system_prompt: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int | None = None,
) -> AsyncIterator[str]:
    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.LLM_MODEL,
        "messages": [{"role": "system", "content": system_prompt}, *messages],
        "stream": True,
        "temperature": 0.2,
        "max_tokens": max_tokens or settings.LLM_MAX_TOKENS,
    }
    headers = {"Authorization": f"Bearer {settings.LLM_API_KEY}"}

    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream("POST", url, json=payload, headers=headers) as response:
                response.raise_for_status()
                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    data = line.removeprefix("data:").strip()
                    if not data or data == "[DONE]":
                        continue
                    event = json.loads(data)
                    delta = event.get("choices", [{}])[0].get("delta", {})
                    text = delta.get("content")
                    if text:
                        yield text
    except (httpx.HTTPError, OSError, json.JSONDecodeError) as exc:
        raise LLMUnavailableError(f"Local LLM unavailable at {url}: {exc}") from exc


def _anthropic_messages(messages: list[dict[str, str]]) -> list[dict[str, str]]:
    return [
        {"role": message["role"], "content": message["content"]}
        for message in messages
        if message["role"] in {"user", "assistant"}
    ]


def _anthropic_stream_token(event: dict) -> str | None:
    if event.get("type") != "content_block_delta":
        return None
    delta = event.get("delta") or {}
    if delta.get("type") == "text_delta" and delta.get("text"):
        return str(delta["text"])
    return None


async def _stream_anthropic_messages(
    system_prompt: str,
    messages: list[dict[str, str]],
    *,
    max_tokens: int | None = None,
    model: str | None = None,
) -> AsyncIterator[str]:
    """Stream via Anthropic Messages API (no Claude Code subprocess)."""
    if not settings.ANTHROPIC_API_KEY:
        raise LLMUnavailableError("ANTHROPIC_API_KEY is required for Anthropic mode")

    payload = {
        "model": model or settings.ANTHROPIC_MODEL,
        "max_tokens": max_tokens or settings.LLM_MAX_TOKENS,
        "system": system_prompt,
        "messages": _anthropic_messages(messages),
        "stream": True,
        "temperature": 0.2,
    }
    headers = {
        "x-api-key": settings.ANTHROPIC_API_KEY,
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }

    try:
        async with httpx.AsyncClient(timeout=None) as client:
            async with client.stream(
                "POST",
                ANTHROPIC_MESSAGES_URL,
                json=payload,
                headers=headers,
            ) as response:
                if response.status_code >= 400:
                    detail = (await response.aread()).decode("utf-8", errors="replace")
                    raise LLMUnavailableError(
                        f"Anthropic API error ({response.status_code}): {detail[:500]}"
                    )

                async for line in response.aiter_lines():
                    if not line.startswith("data:"):
                        continue
                    raw = line.removeprefix("data:").strip()
                    if not raw:
                        continue
                    try:
                        event = json.loads(raw)
                    except json.JSONDecodeError:
                        continue
                    token = _anthropic_stream_token(event)
                    if token:
                        yield token
    except LLMUnavailableError:
        raise
    except (httpx.HTTPError, OSError) as exc:
        raise LLMUnavailableError(f"Anthropic API unavailable: {exc}") from exc


async def stream_chat(
    system_prompt: str,
    messages: list[dict[str, str]],
    *,
    provider: LLMProvider | None = None,
    max_tokens: int | None = None,
    model: str | None = None,
) -> AsyncIterator[str]:
    active = provider or settings.LLM_PROVIDER
    if active == LLMProvider.anthropic:
        async for token in _stream_anthropic_messages(
            system_prompt, messages, max_tokens=max_tokens, model=model
        ):
            yield token
        return

    async for token in _stream_llamacpp(system_prompt, messages, max_tokens=max_tokens):
        yield token
