"""Structured RAG retrieval tools (agent-ready, no text-to-SQL)."""

from __future__ import annotations

import asyncio
from datetime import date
from uuid import UUID

from sqlalchemy import func, or_, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.models.episode import Episode
from app.models.episode_topic import EpisodeTopic
from app.models.transcript_chunk import TranscriptChunk
from app.rag.embeddings import embed_query
from app.schemas.rag import ChunkHit, EpisodeSummary


async def filter_episodes(
    db: AsyncSession,
    *,
    topics: list[str] | None = None,
    guest: str | None = None,
    published_after: date | None = None,
    published_before: date | None = None,
    search: str | None = None,
    limit: int = 50,
) -> list[EpisodeSummary]:
    """SQL metadata filter over episodes + topic index."""
    stmt = select(Episode).distinct()

    if topics:
        normalized = [t.strip().lower().replace(" ", "-") for t in topics]
        stmt = stmt.join(EpisodeTopic, EpisodeTopic.episode_id == Episode.id).where(
            EpisodeTopic.topic_slug.in_(normalized)
        )

    if guest:
        pattern = f"%{guest.strip()}%"
        stmt = stmt.where(
            or_(
                Episode.guest.ilike(pattern),
                Episode.slug.ilike(pattern.replace(" ", "-")),
            )
        )

    if published_after:
        stmt = stmt.where(Episode.publish_date >= published_after)
    if published_before:
        stmt = stmt.where(Episode.publish_date <= published_before)

    if search:
        pattern = f"%{search.strip()}%"
        stmt = stmt.where(
            or_(
                Episode.title.ilike(pattern),
                Episode.description.ilike(pattern),
                Episode.guest.ilike(pattern),
            )
        )

    stmt = stmt.order_by(Episode.publish_date.desc().nullslast(), Episode.guest.asc())
    stmt = stmt.limit(min(limit, 200))

    result = await db.execute(stmt)
    episodes = result.scalars().unique().all()

    summaries: list[EpisodeSummary] = []
    for episode in episodes:
        topic_result = await db.execute(
            select(EpisodeTopic.topic_slug).where(EpisodeTopic.episode_id == episode.id)
        )
        topic_slugs = list(topic_result.scalars().all())
        summaries.append(
            EpisodeSummary(
                id=episode.id,
                slug=episode.slug,
                guest=episode.guest,
                title=episode.title,
                description=episode.description,
                publish_date=episode.publish_date,
                youtube_url=episode.youtube_url,
                topics=topic_slugs,
            )
        )

    return summaries


async def search_transcript_chunks(
    db: AsyncSession,
    *,
    query: str,
    episode_ids: list[UUID] | None = None,
    limit: int | None = None,
    min_score: float | None = None,
) -> list[ChunkHit]:
    """Scoped vector search over transcript chunks."""
    if not query.strip():
        return []

    threshold = min_score if min_score is not None else settings.RAG_MIN_SCORE
    top_k = limit if limit is not None else settings.RAG_RETRIEVAL_LIMIT
    query_vector = (await asyncio.to_thread(embed_query, query)).tolist()
    distance = TranscriptChunk.embedding.cosine_distance(query_vector).label("distance")

    stmt = (
        select(TranscriptChunk, Episode, distance)
        .join(Episode, Episode.id == TranscriptChunk.episode_id)
        .order_by(distance)
        .limit(min(top_k, 20))
    )

    if episode_ids:
        stmt = stmt.where(TranscriptChunk.episode_id.in_(episode_ids))

    result = await db.execute(stmt)
    hits: list[ChunkHit] = []

    for chunk, episode, dist in result.all():
        score = 1.0 - float(dist)
        if score < threshold:
            continue
        hits.append(
            ChunkHit(
                chunk_id=chunk.id,
                episode_id=episode.id,
                chunk_index=chunk.chunk_index,
                text=chunk.text,
                score=round(score, 4),
                guest=episode.guest,
                title=episode.title,
                youtube_url=episode.youtube_url,
                publish_date=episode.publish_date,
                slug=episode.slug,
            )
        )

    return hits


async def rag_status(db: AsyncSession) -> dict[str, int]:
    episodes = await db.execute(select(func.count()).select_from(Episode))
    chunks = await db.execute(select(func.count()).select_from(TranscriptChunk))
    topics = await db.execute(select(func.count()).select_from(EpisodeTopic))
    return {
        "episodes": int(episodes.scalar_one()),
        "chunks": int(chunks.scalar_one()),
        "topics": int(topics.scalar_one()),
    }
