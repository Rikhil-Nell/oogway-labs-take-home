"""Grounded conversation orchestration over persisted history and RAG."""

from __future__ import annotations

import asyncio
import logging
import re
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from sqlmodel.ext.asyncio.session import AsyncSession

from app.agents.memory import apply_memory_updates, user_memory_context
from app.agents.context import build_messages, recent_history
from app.agents.llm import LLMUnavailableError, stream_chat
from app.agents.provider import model_for_provider, resolve_provider
from app.agents.prompts import max_tokens_for_mode, system_prompt_for
from app.agents.rag_agent import plan_retrieval
from app.core.config import LLMProvider, settings
from app.controllers import artifact_controller, session_controller
from app.models.message import Message
from app.models.session import Session
from app.models.user import User
from app.schemas.artifact import ArtifactCreate, ArtifactFormat
from app.schemas.rag import ChunkHit
from app.schemas.session import ChatMode

logger = logging.getLogger(__name__)


@dataclass(frozen=True)
class AgentEvent:
    event: str
    data: dict[str, Any]


def _citation(hit: ChunkHit) -> dict[str, Any]:
    score = float(hit.score)
    if score != score or score in {float("inf"), float("-inf")}:  # NaN / Inf guard
        score = 0.0
    return {
        "chunk_id": str(hit.chunk_id),
        "episode_id": str(hit.episode_id),
        "guest": hit.guest,
        "title": hit.title,
        "youtube_url": hit.youtube_url,
        "excerpt": hit.text[:600].strip(),
        "score": score,
    }


async def _retrieve(db: AsyncSession, query: str) -> list[ChunkHit]:
    """Backward-compatible alias for tests — delegates to bundled retrieval."""
    from app.agents.rag_agent import _bundled_retrieve

    return await _bundled_retrieve(db, query)


def _artifact_format(mode: ChatMode, content: str) -> ArtifactFormat:
    if mode != ChatMode.ARTIFACT:
        return ArtifactFormat.MARKDOWN
    lowered = content.lower()
    markdown_hints = ("markdown", "plain text", "md only", "text only", "markdown only")
    if any(hint in lowered for hint in markdown_hints):
        return ArtifactFormat.MARKDOWN
    return ArtifactFormat.HTML


def _artifact_title(response_text: str, user_content: str, fmt: ArtifactFormat) -> str:
    if fmt == ArtifactFormat.MARKDOWN:
        for line in response_text.splitlines():
            stripped = line.strip()
            if stripped.startswith("#"):
                return stripped.lstrip("#").strip()[:255]
    if fmt == ArtifactFormat.HTML:
        match = re.search(r"<h1[^>]*>(.*?)</h1>", response_text, flags=re.IGNORECASE | re.DOTALL)
        if match:
            plain = re.sub(r"<[^>]+>", "", match.group(1)).strip()
            if plain:
                return plain[:255]
    fallback = user_content.strip().replace("\n", " ")[:80]
    return (fallback or "Generated artifact")[:255]


async def run_conversation(
    *,
    session: Session,
    user: User,
    db: AsyncSession,
    content: str,
    mode: ChatMode,
) -> AsyncIterator[AgentEvent]:
    history_models = await session_controller.list_session_messages(session.id, user, db)
    history = recent_history(history_models, mode=mode)

    user_message = Message(
        session_id=session.id,
        role="user",
        content=content.strip(),
        extra_data={"mode": mode.value},
    )
    db.add(user_message)
    if apply_memory_updates(user, content):
        db.add(user)
    if not session.title:
        session.title = content.strip().replace("\n", " ")[:80]
        db.add(session)
    await db.flush()
    await db.commit()

    yield AgentEvent("status", {"phase": "planning"})
    active_provider = resolve_provider(user)
    try:
        retrieval = await plan_retrieval(
            db,
            content=content,
            mode=mode,
            provider=active_provider,
        )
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

    hits = retrieval.hits
    if retrieval.searched:
        yield AgentEvent("status", {"phase": "retrieving", "retrieval_hits": len(hits)})

    citations = [_citation(hit) for hit in hits]
    for citation in citations:
        yield AgentEvent("citation", citation)

    yield AgentEvent(
        "status",
        {
            "phase": "creating_artifact" if mode == ChatMode.ARTIFACT else "generating",
            "retrieval_hits": len(hits),
        },
    )

    response_parts: list[str] = []
    artifact_format = _artifact_format(mode, content)
    output_budget = max_tokens_for_mode(mode)
    estimated_input_tokens = 0
    context_remaining = 0
    try:
        messages = build_messages(history, content, hits)
        memory_block = user_memory_context(user)
        system_prompt = system_prompt_for(
            mode,
            html_artifact=artifact_format == ArtifactFormat.HTML,
            user_memory=memory_block,
        )
        estimated_input_tokens = (
            len(system_prompt) + sum(len(message["content"]) for message in messages)
        ) // 4
        context_remaining = max(
            0,
            settings.LLM_CONTEXT_SIZE
            - estimated_input_tokens
            - output_budget,
        )
        llm_model = model_for_provider(active_provider)
        yield AgentEvent(
            "status",
            {
                "phase": "creating_artifact" if mode == ChatMode.ARTIFACT else "generating",
                "model": llm_model,
                "retrieval_hits": len(hits),
            },
        )
        token_count = 0
        async for token in stream_chat(
            system_prompt,
            messages,
            provider=active_provider,
            max_tokens=output_budget,
            model=llm_model if active_provider == LLMProvider.anthropic else None,
        ):
            response_parts.append(token)
            token_count += 1
            if mode != ChatMode.ARTIFACT:
                yield AgentEvent("token", {"text": token})
            elif token_count == 1 or token_count % 16 == 0:
                yield AgentEvent(
                    "progress",
                    {
                        "phase": "creating_artifact",
                        "chars": sum(len(part) for part in response_parts),
                    },
                )
    except LLMUnavailableError as exc:
        yield AgentEvent("error", {"detail": str(exc)})
        return

    response_text = "".join(response_parts).strip()
    extra_data: dict[str, Any] = {
        "mode": mode.value,
        "retrieval_hits": len(hits),
        "estimated_input_tokens": estimated_input_tokens,
        "context_remaining": context_remaining,
        "llm_provider": active_provider.value,
        "llm_model": llm_model,
    }
    chat_content = response_text
    payload: dict[str, Any] = {
        "citations": citations,
        "usage": {
            "estimated_input_tokens": estimated_input_tokens,
            "context_remaining": context_remaining,
        },
    }

    if mode == ChatMode.ARTIFACT:
        artifact = await artifact_controller.create_artifact(
            session.id,
            ArtifactCreate(
                title=_artifact_title(response_text, content, artifact_format),
                format=artifact_format,
                content=response_text,
            ),
            user,
            db,
        )
        chat_content = f"Created **{artifact.title}**. Open the artifact panel to preview."
        extra_data["artifact_id"] = str(artifact.id)
        extra_data["artifact_title"] = artifact.title
        extra_data["artifact_format"] = str(artifact.format)
        payload["artifact_id"] = str(artifact.id)
        yield AgentEvent(
            "artifact",
            {
                "id": str(artifact.id),
                "title": artifact.title,
                "format": artifact.format,
            },
        )

    assistant_message = Message(
        session_id=session.id,
        role="assistant",
        content=chat_content,
        citations=citations or None,
        extra_data=extra_data,
    )
    db.add(assistant_message)
    await db.flush()
    await db.refresh(assistant_message)

    payload["message_id"] = str(assistant_message.id)
    await db.commit()
    yield AgentEvent("done", payload)
    await asyncio.sleep(0)
