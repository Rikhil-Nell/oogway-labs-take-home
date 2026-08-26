"""Startup and CLI seeding for transcript corpus."""

from __future__ import annotations

import argparse
import asyncio
import logging

from app.core.config import settings
from app.core.logging import configure_logging
from app.db.database import AsyncSessionLocal
from app.rag.ingest import episode_count, ingest_corpus
from app.rag.ingest_state import (
    IngestPhase,
    mark_ingest_failed,
    mark_ingest_ready,
    mark_ingest_skipped,
    mark_ingest_started,
)
from app.rag.corpus import ensure_corpus
from app.rag.embeddings import embed_query, embedding_model_ready
from app.rag.restore import restore_seed_bundle
from app.rag.seed_bundle import bundle_is_ready, download_seed_bundle

logger = logging.getLogger(__name__)


def _corpus_episode_total_on_disk() -> int | None:
    target_dir = settings.transcript_repo_dir_resolved
    episodes_dir = target_dir / "episodes"
    if not episodes_dir.is_dir():
        return None
    return sum(
        1
        for episode_dir in episodes_dir.iterdir()
        if episode_dir.is_dir() and (episode_dir / "transcript.md").is_file()
    )


def _corpus_episode_total() -> int:
    on_disk = _corpus_episode_total_on_disk()
    if on_disk:
        return on_disk
    target_dir = settings.transcript_repo_dir_resolved
    ensure_corpus(target_dir)
    return _corpus_episode_total_on_disk() or 0


async def run_seed(*, force: bool = False) -> dict[str, int | bool]:
    async with AsyncSessionLocal() as session:
        stats = await ingest_corpus(session, force=force)
        await session.commit()
        return stats


async def _try_restore(session) -> dict[str, int | bool] | None:
    if not settings.AUTO_RESTORE_SEED:
        return None

    if not bundle_is_ready():
        await mark_ingest_started(IngestPhase.DOWNLOADING_SEED, "Downloading pre-built RAG seed bundle")
        await asyncio.to_thread(download_seed_bundle)
    if not bundle_is_ready():
        return None

    await mark_ingest_started(IngestPhase.RESTORING, "Restoring pre-built RAG seed bundle")
    result = await restore_seed_bundle(session)
    if result.get("restored"):
        await session.commit()
        return result
    return None


async def prewarm_embeddings_if_ready() -> None:
    """Load the query embedding model after startup so the first chat is fast."""
    if not settings.PREWARM_EMBEDDINGS or not embedding_model_ready():
        return

    try:
        async with AsyncSessionLocal() as session:
            if await episode_count(session) == 0:
                return
    except Exception as exc:
        logger.warning("Skipping embedding prewarm — database unavailable: %s", exc)
        return

    try:
        await asyncio.to_thread(lambda: embed_query("product growth"))
        logger.info("Embedding model prewarmed for RAG retrieval")
    except asyncio.CancelledError:
        raise
    except Exception as exc:
        logger.warning("Embedding prewarm failed: %s", exc)


async def seed_background() -> None:
    """Non-blocking startup path: restore tarball first, else embed corpus."""
    try:
        if settings.MODE.value == "testing":
            await mark_ingest_skipped("Testing mode — ingest disabled")
            return

        if not settings.AUTO_INGEST and not settings.AUTO_RESTORE_SEED:
            await mark_ingest_skipped("AUTO_INGEST and AUTO_RESTORE_SEED disabled")
            return

        await mark_ingest_started(IngestPhase.PENDING, "Checking RAG corpus")

        async with AsyncSessionLocal() as session:
            existing = await episode_count(session)
            corpus_total = await asyncio.to_thread(_corpus_episode_total_on_disk)

            if existing > 0 and corpus_total and existing >= corpus_total:
                await mark_ingest_ready(episodes=existing, message="RAG corpus already loaded")
                return

            if existing > 0 and corpus_total:
                logger.warning(
                    "Partial RAG corpus detected (%d / %d episodes) — resuming ingest",
                    existing,
                    corpus_total,
                )

            restored = await _try_restore(session)
            if restored and restored.get("restored"):
                episodes = int(restored["episodes"])
                await mark_ingest_ready(
                    episodes=episodes,
                    message=f"Restored {episodes} episodes from seed bundle",
                )
                return

            if not settings.AUTO_INGEST:
                await mark_ingest_skipped("No seed bundle and AUTO_INGEST disabled")
                return

            await mark_ingest_started(
                IngestPhase.DOWNLOADING_CORPUS,
                "Downloading transcript corpus (slow path — run setup.py for seed bundle)",
            )
            stats = await ingest_corpus(session, force=False)
            await session.commit()

            if stats.get("skipped"):
                await mark_ingest_ready(episodes=int(stats["episodes"]))
                return

            episodes = int(stats["episodes"])
            await mark_ingest_ready(
                episodes=episodes,
                message=f"Ingested {episodes} episodes with embeddings",
            )
    except asyncio.CancelledError:
        logger.info("Background ingest cancelled during shutdown")
        raise
    except Exception as exc:
        logger.error("Background seed failed: %s", exc, exc_info=True)
        await mark_ingest_failed(str(exc))


def launch_seed_background() -> asyncio.Task:
    async def _deferred_start() -> None:
        # Let the server bind and serve health checks before heavy ingest work.
        await asyncio.sleep(1)
        await seed_background()
        await prewarm_embeddings_if_ready()

    return asyncio.create_task(_deferred_start(), name="rag-seed-background")


async def seed_if_empty() -> None:
    """Blocking compatibility wrapper — prefer launch_seed_background()."""
    await seed_background()


def main() -> None:
    configure_logging()
    parser = argparse.ArgumentParser(description="Seed Lenny transcript corpus into Postgres")
    parser.add_argument("--force", action="store_true", help="Re-ingest even if episodes exist")
    args = parser.parse_args()
    stats = asyncio.run(run_seed(force=args.force))
    print(stats)


if __name__ == "__main__":
    main()
