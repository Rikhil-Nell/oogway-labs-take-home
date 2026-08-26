"""Context packing for bounded local-model conversations."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from app.models.message import Message
from app.schemas.rag import ChunkHit
from app.schemas.session import ChatMode


@dataclass(frozen=True)
class ChatTurn:
    role: str
    content: str


def recent_history(
    messages: Iterable[Message],
    *,
    mode: ChatMode = ChatMode.CHAT,
    limit: int | None = None,
) -> list[ChatTurn]:
    from app.agents.prompts import history_limit_for_mode

    cap = limit if limit is not None else history_limit_for_mode(mode)
    items = list(messages)[-cap:]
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
    body = user_content.strip()
    if hits:
        sources = source_context(hits)
        body = f"{body}\n\nSOURCES:\n{sources}"
    messages.append({"role": "user", "content": body})
    return messages
