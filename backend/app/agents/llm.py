"""Streaming LLM adapters for local llama.cpp and Anthropic."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from typing import Any

import httpx

from app.core.config import LLMProvider, settings


class LLMUnavailableError(RuntimeError):
    """Raised when the configured model provider cannot serve a request."""


async def _stream_llamacpp(
    system_prompt: str,
    messages: list[dict[str, str]],
) -> AsyncIterator[str]:
    url = f"{settings.LLM_BASE_URL.rstrip('/')}/chat/completions"
    payload = {
        "model": settings.LLM_MODEL,
        "messages": [{"role": "system", "content": system_prompt}, *messages],
        "stream": True,
        "temperature": 0.2,
        "max_tokens": settings.LLM_MAX_TOKENS,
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


def _agent_prompt(messages: list[dict[str, str]]) -> str:
    transcript = "\n\n".join(
        f"{item['role'].upper()}:\n{item['content']}" for item in messages
    )
    return f"CONVERSATION:\n{transcript}"


async def _stream_claude_agent_sdk(
    system_prompt: str,
    messages: list[dict[str, str]],
) -> AsyncIterator[str]:
    if not settings.ANTHROPIC_API_KEY:
        raise LLMUnavailableError("ANTHROPIC_API_KEY is required for Anthropic mode")

    try:
        from claude_agent_sdk import ClaudeAgentOptions, query
        from claude_agent_sdk.types import StreamEvent
    except ImportError as exc:
        raise LLMUnavailableError(
            "Claude Agent SDK is not installed; run `uv sync --extra agent`"
        ) from exc

    options = ClaudeAgentOptions(
        model=settings.ANTHROPIC_MODEL,
        include_partial_messages=True,
        max_turns=1,
        allowed_tools=[],
        system_prompt=system_prompt,
        env={"ANTHROPIC_API_KEY": settings.ANTHROPIC_API_KEY},
    )
    try:
        async for message in query(
            prompt=_agent_prompt(messages),
            options=options,
        ):
            if not isinstance(message, StreamEvent):
                continue
            event: dict[str, Any] = message.event
            if event.get("type") != "content_block_delta":
                continue
            delta = event.get("delta", {})
            if delta.get("type") == "text_delta" and delta.get("text"):
                yield str(delta["text"])
    except Exception as exc:
        raise LLMUnavailableError(f"Anthropic Agent SDK request failed: {exc}") from exc


async def stream_chat(
    system_prompt: str,
    messages: list[dict[str, str]],
) -> AsyncIterator[str]:
    if settings.LLM_PROVIDER == LLMProvider.anthropic:
        async for token in _stream_claude_agent_sdk(system_prompt, messages):
            yield token
        return

    async for token in _stream_llamacpp(system_prompt, messages):
        yield token
