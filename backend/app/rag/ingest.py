"""Ingest Lenny transcript corpus into Postgres + pgvector."""

from __future__ import annotations

import asyncio
import logging
import time
from pathlib import Path

from sqlalchemy import delete, func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.models.episode import Episode
from app.models.episode_topic import EpisodeTopic
from app.models.transcript_chunk import TranscriptChunk
from app.rag.chunking import chunk_text
from app.rag.corpus import ensure_corpus
from app.rag.embeddings import embed_documents
from app.rag.parser import load_corpus

logger = logging.getLogger(__name__)


async def episode_count(db: AsyncSession) -> int:
    result = await db.execute(select(func.count()).select_from(Episode))
    return int(result.scalar_one())


async def existing_episode_slugs(db: AsyncSession) -> set[str]:
    result = await db.execute(select(Episode.slug))
    return {row[0] for row in result.all()}


async def ingest_corpus(
    db: AsyncSession,
    *,
    force: bool = False,
    repo_dir: Path | None = None,
) -> dict[str, int]:
    """Load markdown corpus into episodes, topics, and embedded chunks."""
    target_dir = Path(repo_dir or settings.transcript_repo_dir_resolved)

    ensure_corpus(target_dir)
    parsed_episodes = load_corpus(
        episodes_dir=target_dir / "episodes",
        index_dir=target_dir / "index",
    )
    if not parsed_episodes:
        raise RuntimeError(f"No episodes found under {target_dir}")

    corpus_total = len(parsed_episodes)
    already_loaded = await existing_episode_slugs(db) if not force else set()

    if force:
        await db.execute(delete(TranscriptChunk))
        await db.execute(delete(EpisodeTopic))
        await db.execute(delete(Episode))
        await db.commit()
        already_loaded = set()

    if not force and len(already_loaded) >= corpus_total:
        logger.info("Skipping ingest — %d / %d episodes already loaded", len(already_loaded), corpus_total)
        return {"episodes": len(already_loaded), "skipped": True}

    pending = [ep for ep in parsed_episodes if ep.slug not in already_loaded]
    if not pending:
        logger.info("Skipping ingest — corpus complete (%d episodes)", corpus_total)
        return {"episodes": corpus_total, "skipped": True}

    from app.rag.ingest_state import IngestPhase, mark_ingest_progress

    episodes_done = len(already_loaded)
    if episodes_done:
        logger.info(
            "Resuming ingest — %d / %d episodes already loaded, %d remaining",
            episodes_done,
            corpus_total,
            len(pending),
        )

    await mark_ingest_progress(
        phase=IngestPhase.INGESTING,
        message="Embedding transcript chunks",
        episodes_total=corpus_total,
        episodes_done=episodes_done,
    )

    episodes_created = episodes_done
    topics_created = 0
    chunks_created = 0

    batch_size = settings.INGEST_EMBED_BATCH_SIZE
    episode_sleep_s = max(0, settings.INGEST_EPISODE_SLEEP_MS) / 1000
    last_progress_log = time.monotonic()

    for parsed in pending:
        await asyncio.sleep(0)
        episode = Episode(
            slug=parsed.slug,
            guest=parsed.guest,
            title=parsed.title,
            description=parsed.description,
            publish_date=parsed.publish_date,
            youtube_url=parsed.youtube_url,
            video_id=parsed.video_id,
            duration_seconds=parsed.duration_seconds,
            duration=parsed.duration,
            view_count=parsed.view_count,
            channel=parsed.channel,
            source_path=parsed.source_path,
        )
        db.add(episode)
        await db.flush()
        await db.refresh(episode)
        episodes_created += 1

        for topic_slug in parsed.topics:
            db.add(EpisodeTopic(episode_id=episode.id, topic_slug=topic_slug))
            topics_created += 1

        pieces = chunk_text(
            parsed.transcript,
            chunk_size=settings.RAG_CHUNK_SIZE,
            overlap=settings.RAG_CHUNK_OVERLAP,
        )
        if not pieces:
            await db.commit()
            await mark_ingest_progress(episodes_done=episodes_created)
            if episode_sleep_s:
                await asyncio.sleep(episode_sleep_s)
            continue

        for batch_start in range(0, len(pieces), batch_size):
            batch = pieces[batch_start : batch_start + batch_size]
            vectors = embed_documents(batch)
            for offset, text in enumerate(batch):
                vector = vectors[offset]
                chunk_index = batch_start + offset
                db.add(
                    TranscriptChunk(
                        episode_id=episode.id,
                        chunk_index=chunk_index,
                        text=text,
                        embedding=vector.tolist(),
                    )
                )
                chunks_created += 1

        await db.commit()

        await mark_ingest_progress(episodes_done=episodes_created)
        now = time.monotonic()
        if now - last_progress_log >= 60 or episodes_created == corpus_total:
            logger.info("Ingested %d / %d episodes...", episodes_created, corpus_total)
            last_progress_log = now

        if episode_sleep_s:
            await asyncio.sleep(episode_sleep_s)

    await db.flush()
    logger.info(
        "Ingest complete: episodes=%d topics=%d chunks=%d",
        episodes_created,
        topics_created,
        chunks_created,
    )
    return {
        "episodes": episodes_created,
        "topics": topics_created,
        "chunks": chunks_created,
        "skipped": False,
    }
