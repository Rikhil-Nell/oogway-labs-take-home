"""Grounded conversation orchestration over persisted history and RAG."""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from sqlmodel.ext.asyncio.session import AsyncSession

from app.agents.context import build_messages, recent_history
from app.agents.llm import LLMUnavailableError, stream_chat
from app.agents.prompts import system_prompt_for
from app.core.config import settings
from app.controllers import artifact_controller, session_controller
from app.models.message import Message
from app.models.session import Session
from app.models.user import User
from app.rag.tools import filter_episodes, search_transcript_chunks
from app.schemas.artifact import ArtifactCreate, ArtifactFormat
from app.schemas.rag import ChunkHit
from app.schemas.session import ChatMode

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AgentEvent:
    event: str
    data: dict[str, Any]


def _citation(hit: ChunkHit) -> dict[str, Any]:
    return {
        "chunk_id": str(hit.chunk_id),
        "episode_id": str(hit.episode_id),
        "guest": hit.guest,
        "title": hit.title,
        "youtube_url": hit.youtube_url,
        "excerpt": hit.text[:600].strip(),
        "score": hit.score,
    }


async def _retrieve(db: AsyncSession, query: str) -> list[ChunkHit]:
    """Prefer metadata-scoped retrieval, then fall back to the full corpus."""
    candidates = await filter_episodes(db, search=query, limit=20)
    episode_ids = [candidate.id for candidate in candidates] or None
    hits = await search_transcript_chunks(
        db,
        query=query,
        episode_ids=episode_ids,
        limit=5,
    )
    if not hits and episode_ids:
        hits = await search_transcript_chunks(db, query=query, limit=5)
    return hits


async def run_conversation(
    *,
    session: Session,
    user: User,
    db: AsyncSession,
    content: str,
    mode: ChatMode,
) -> AsyncIterator[AgentEvent]:
    history_models = await session_controller.list_session_messages(session.id, user, db)
    history = recent_history(history_models)

    user_message = Message(
        session_id=session.id,
        role="user",
        content=content.strip(),
        extra_data={"mode": mode.value},
    )
    db.add(user_message)
    if not session.title:
        session.title = content.strip().replace("\n", " ")[:80]
        db.add(session)
    await db.flush()

    yield AgentEvent("status", {"phase": "retrieving"})
    try:
        hits = await _retrieve(db, content)
    except Exception as exc:
        logger.error("RAG retrieval failed for session %s: %s", session.id, exc, exc_info=True)
        yield AgentEvent(
            "error",
            {
                "detail": (
                    "Transcript retrieval is not ready. Check /api/v1/rag/status "
                    "and confirm the embedding model is installed."
                )
            },
        )
        return
    citations = [_citation(hit) for hit in hits]
    for citation in citations:
        yield AgentEvent("citation", citation)

    yield AgentEvent(
        "status",
        {
            "phase": "generating",
            "retrieval_hits": len(hits),
        },
    )

    response_parts: list[str] = []
    artifact_format = (
        ArtifactFormat.HTML
        if mode == ChatMode.ARTIFACT and "html" in content.lower()
        else ArtifactFormat.MARKDOWN
    )
    estimated_input_tokens = 0
    context_remaining = 0
    try:
        messages = build_messages(history, content, hits)
        system_prompt = system_prompt_for(
            mode,
            html_artifact=artifact_format == ArtifactFormat.HTML,
        )
        estimated_input_tokens = (
            len(system_prompt) + sum(len(message["content"]) for message in messages)
        ) // 4
        context_remaining = max(
            0,
            settings.LLM_CONTEXT_SIZE
            - estimated_input_tokens
            - settings.LLM_MAX_TOKENS,
        )
        async for token in stream_chat(
            system_prompt,
            messages,
        ):
            response_parts.append(token)
            yield AgentEvent("token", {"text": token})
    except LLMUnavailableError as exc:
        yield AgentEvent("error", {"detail": str(exc)})
        return

    response_text = "".join(response_parts).strip()
    assistant_message = Message(
        session_id=session.id,
        role="assistant",
        content=response_text,
        citations=citations or None,
        extra_data={
            "mode": mode.value,
            "retrieval_hits": len(hits),
            "estimated_input_tokens": estimated_input_tokens,
            "context_remaining": context_remaining,
        },
    )
    db.add(assistant_message)
    await db.flush()
    await db.refresh(assistant_message)

    payload: dict[str, Any] = {
        "message_id": str(assistant_message.id),
        "citations": citations,
        "usage": {
            "estimated_input_tokens": estimated_input_tokens,
            "context_remaining": context_remaining,
        },
    }
    if mode == ChatMode.ARTIFACT:
        first_line = (
            content.strip()[:80]
            if artifact_format == ArtifactFormat.HTML
            else response_text.splitlines()[0].lstrip("# ").strip()
        )
        artifact = await artifact_controller.create_artifact(
            session.id,
            ArtifactCreate(
                title=(first_line or "Generated artifact")[:255],
                format=artifact_format,
                content=response_text,
            ),
            user,
            db,
        )
        payload["artifact_id"] = str(artifact.id)
        yield AgentEvent(
            "artifact",
            {
                "id": str(artifact.id),
                "title": artifact.title,
                "format": artifact.format,
            },
        )
    yield AgentEvent("done", payload)
