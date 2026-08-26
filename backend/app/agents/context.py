"""Context packing for bounded local-model conversations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.core.config import settings
from app.models.message import Message
from app.schemas.rag import ChunkHit


@dataclass(frozen=True)
class ChatTurn:
    role: str
    content: str


def recent_history(messages: Iterable[Message]) -> list[ChatTurn]:
    items = list(messages)[-settings.CHAT_MAX_HISTORY_MESSAGES :]
    return [
        ChatTurn(role=item.role, content=item.content)
        for item in items
        if item.role in {"user", "assistant"}
    ]


def source_context(hits: list[ChunkHit], max_chars: int = 12_000) -> str:
    """Pack sources deterministically and keep within the 8k local context."""
    blocks: list[str] = []
    used = 0
    for index, hit in enumerate(hits, start=1):
        block = (
            f"[{index}] {hit.guest} — {hit.title}\n"
            f"Episode: {hit.youtube_url or 'No URL'}\n"
            f"Excerpt:\n{hit.text.strip()}"
        )
        if used + len(block) > max_chars and blocks:
            break
        blocks.append(block)
        used += len(block)
    return "\n\n".join(blocks)


def build_messages(
    history: list[ChatTurn],
    user_content: str,
    hits: list[ChunkHit],
) -> list[dict[str, str]]:
    messages = [{"role": turn.role, "content": turn.content} for turn in history]
    sources = source_context(hits)
    messages.append(
        {
            "role": "user",
            "content": f"{user_content.strip()}\n\nSOURCES:\n{sources or 'No relevant sources found.'}",
        }
    )
    return messages
