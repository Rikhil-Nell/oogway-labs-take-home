"""Agentic RAG — the model decides when to call hierarchical retrieval tools."""

from __future__ import annotations

import json
import logging
from dataclasses import dataclass, field
from typing import Any
from uuid import UUID

import httpx
from sqlmodel.ext.asyncio.session import AsyncSession

from app.agents.llm import ANTHROPIC_MESSAGES_URL, ANTHROPIC_VERSION, LLMUnavailableError
from app.core.config import LLMProvider, settings
from app.rag.tools import filter_episodes, search_transcript_chunks
from app.schemas.rag import ChunkHit
from app.schemas.session import ChatMode

logger = logging.getLogger(__name__)

RETRIEVAL_PLANNER_PROMPT = """
You are the retrieval planner for Lenny Growth Assistant (Lenny's Podcast transcripts).

You have two hierarchical tools:
1. filter_episodes — metadata filter (guest name, topics, title/description search). Use first to narrow scope.
2. search_transcript_chunks — semantic search over transcript excerpts. Requires a query; optional episode_ids from step 1.

When to search:
- Product, growth, retention, PLG, onboarding, pricing, hiring, episode/guest questions, frameworks, comparisons.
- Ship 30 essays and artifact/doc requests (always search).

When NOT to search (reply with exactly NO_SEARCH and no tool calls):
- Greetings, small talk, thanks, jokes.
- Meta questions about memory, remembering the user, session history, or what you can do.
- Clarifying questions that do not need transcript evidence.

If search is needed, call tools — do not answer the user yourself.
""".strip()

RAG_TOOL_DEFINITIONS: list[dict[str, Any]] = [
    {
        "name": "filter_episodes",
        "description": (
            "Filter episodes by metadata before chunk search. "
            "Use when the user names a guest, topic, or you want to scope by title keywords."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "search": {"type": "string", "description": "Keyword search in title/description/guest"},
                "guest": {"type": "string", "description": "Guest name substring"},
                "topics": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Topic slugs, e.g. product-led-growth",
                },
                "limit": {"type": "integer", "description": "Max episodes (default 20)", "default": 20},
            },
        },
    },
    {
        "name": "search_transcript_chunks",
        "description": (
            "Semantic vector search over transcript chunks. "
            "Use for grounded answers, essays, and artifacts."
        ),
        "input_schema": {
            "type": "object",
            "properties": {
                "query": {"type": "string", "description": "Natural-language search query"},
                "episode_ids": {
                    "type": "array",
                    "items": {"type": "string"},
                    "description": "Optional episode UUIDs from filter_episodes",
                },
                "limit": {"type": "integer", "description": "Max chunks (default 12)", "default": 12},
            },
            "required": ["query"],
        },
    },
]

_CONVERSATIONAL_HINTS = (
    "remember me",
    "do you remember",
    "who am i",
    "what is my name",
    "what can you do",
    "hello",
    "hey there",
    "hi ",
    "thanks",
    "thank you",
)


@dataclass
class RetrievalPlan:
    hits: list[ChunkHit] = field(default_factory=list)
    searched: bool = False


def _is_conversational(content: str) -> bool:
    lowered = content.lower().strip()
    if any(hint in lowered for hint in _CONVERSATIONAL_HINTS):
        return True
    if len(lowered.split()) <= 4 and lowered.startswith(("hi", "hey", "hello")):
        return True
    return False


def _dedupe_hits(hits: list[ChunkHit]) -> list[ChunkHit]:
    seen: set[UUID] = set()
    unique: list[ChunkHit] = []
    for hit in hits:
        if hit.chunk_id in seen:
            continue
        seen.add(hit.chunk_id)
        unique.append(hit)
    return unique


async def _bundled_retrieve(db: AsyncSession, query: str) -> list[ChunkHit]:
    """Legacy combined path used when the local model has no tool API."""
    limit = settings.RAG_RETRIEVAL_LIMIT
    candidates = await filter_episodes(db, search=query, limit=20)
    episode_ids = [candidate.id for candidate in candidates] or None
    hits = await search_transcript_chunks(
        db,
        query=query,
        episode_ids=episode_ids,
        limit=limit,
    )
    if not hits and episode_ids:
        hits = await search_transcript_chunks(db, query=query, limit=limit)
    return hits


async def _execute_tool(
    db: AsyncSession,
    name: str,
    tool_input: dict[str, Any],
    *,
    episode_scope: list[UUID],
) -> tuple[str, list[ChunkHit]]:
    if name == "filter_episodes":
        episodes = await filter_episodes(
            db,
            search=tool_input.get("search"),
            guest=tool_input.get("guest"),
            topics=tool_input.get("topics"),
            limit=int(tool_input.get("limit") or 20),
        )
        episode_scope.clear()
        episode_scope.extend(episode.id for episode in episodes)
        payload = [
            {
                "id": str(episode.id),
                "guest": episode.guest,
                "title": episode.title,
                "topics": episode.topics,
            }
            for episode in episodes
        ]
        return json.dumps({"episodes": payload, "count": len(payload)}), []

    if name == "search_transcript_chunks":
        query = str(tool_input.get("query") or "").strip()
        if not query:
            return json.dumps({"error": "query is required"}), []
        raw_ids = tool_input.get("episode_ids") or []
        episode_ids: list[UUID] | None
        if raw_ids:
            episode_ids = [UUID(str(item)) for item in raw_ids]
        elif episode_scope:
            episode_ids = list(episode_scope)
        else:
            episode_ids = None
        limit = int(tool_input.get("limit") or settings.RAG_RETRIEVAL_LIMIT)
        hits = await search_transcript_chunks(
            db,
            query=query,
            episode_ids=episode_ids,
            limit=limit,
        )
        if not hits and episode_ids:
            hits = await search_transcript_chunks(db, query=query, limit=limit)
        return json.dumps({"chunks": len(hits)}), hits

    return json.dumps({"error": f"unknown tool {name}"}), []


async def _plan_with_anthropic_tools(
    db: AsyncSession,
    *,
    content: str,
    mode: ChatMode,
) -> RetrievalPlan:
    if not settings.ANTHROPIC_API_KEY:
        raise LLMUnavailableError("ANTHROPIC_API_KEY is required for Anthropic mode")

    mode_hint = ""
    if mode in {ChatMode.SHIP30, ChatMode.ARTIFACT}:
        mode_hint = "\n\nMode: content generation — you MUST search the corpus."

    messages: list[dict[str, Any]] = [
        {"role": "user", "content": f"User message:\n{content.strip()}{mode_hint}"}
    ]
    collected: list[ChunkHit] = []
    episode_scope: list[UUID] = []
    searched = False

    headers = {
        "x-api-key": settings.ANTHROPIC_API_KEY,
        "anthropic-version": ANTHROPIC_VERSION,
        "content-type": "application/json",
    }

    async with httpx.AsyncClient(timeout=60.0) as client:
        for _ in range(5):
            payload = {
                "model": settings.ANTHROPIC_MODEL,
                "max_tokens": 800,
                "system": RETRIEVAL_PLANNER_PROMPT,
                "messages": messages,
                "tools": RAG_TOOL_DEFINITIONS,
                "temperature": 0,
            }
            response = await client.post(
                ANTHROPIC_MESSAGES_URL,
                json=payload,
                headers=headers,
            )
            if response.status_code >= 400:
                detail = response.text[:500]
                raise LLMUnavailableError(
                    f"Anthropic retrieval planner error ({response.status_code}): {detail}"
                )
            body = response.json()
            stop_reason = body.get("stop_reason")
            blocks = body.get("content") or []

            if stop_reason != "tool_use":
                text_parts = [
                    block.get("text", "")
                    for block in blocks
                    if block.get("type") == "text"
                ]
                combined = " ".join(text_parts).strip()
                if combined.upper().startswith("NO_SEARCH") or not searched:
                    return RetrievalPlan(hits=[], searched=False)
                return RetrievalPlan(hits=_dedupe_hits(collected), searched=searched)

            messages.append({"role": "assistant", "content": blocks})
            tool_results: list[dict[str, Any]] = []
            for block in blocks:
                if block.get("type") != "tool_use":
                    continue
                searched = True
                result_text, hits = await _execute_tool(
                    db,
                    block["name"],
                    block.get("input") or {},
                    episode_scope=episode_scope,
                )
                collected.extend(hits)
                tool_results.append(
                    {
                        "type": "tool_result",
                        "tool_use_id": block["id"],
                        "content": result_text,
                    }
                )
            messages.append({"role": "user", "content": tool_results})

    return RetrievalPlan(hits=_dedupe_hits(collected), searched=searched)


async def _plan_with_heuristic(
    db: AsyncSession,
    *,
    content: str,
    mode: ChatMode,
) -> RetrievalPlan:
    if mode in {ChatMode.SHIP30, ChatMode.ARTIFACT}:
        hits = await _bundled_retrieve(db, content)
        return RetrievalPlan(hits=hits, searched=True)
    if _is_conversational(content):
        return RetrievalPlan(hits=[], searched=False)
    hits = await _bundled_retrieve(db, content)
    return RetrievalPlan(hits=hits, searched=True)


async def plan_retrieval(
    db: AsyncSession,
    *,
    content: str,
    mode: ChatMode,
    provider: LLMProvider,
) -> RetrievalPlan:
    """Decide whether and how to retrieve transcript evidence."""
    try:
        if provider == LLMProvider.anthropic and settings.ANTHROPIC_API_KEY:
            return await _plan_with_anthropic_tools(db, content=content, mode=mode)
    except LLMUnavailableError:
        raise
    except Exception as exc:
        logger.warning("Agentic retrieval planner failed, using heuristic: %s", exc)
    return await _plan_with_heuristic(db, content=content, mode=mode)
