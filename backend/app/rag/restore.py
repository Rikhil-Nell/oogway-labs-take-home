"""Restore pre-built RAG seed bundle into Postgres via pg_restore."""

from __future__ import annotations

import asyncio
import logging
import shutil
import subprocess

from sqlalchemy import func, select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.models.episode import Episode
from app.models.episode_topic import EpisodeTopic
from app.models.transcript_chunk import TranscriptChunk
from app.rag.seed_bundle import (
    DUMP_FILENAME,
    bundle_extract_dir,
    bundle_is_ready,
    download_seed_bundle,
    read_manifest,
)

logger = logging.getLogger(__name__)


def _pg_restore_available() -> bool:
    return shutil.which("pg_restore") is not None


def _pg_env() -> dict[str, str]:
    import os

    env = os.environ.copy()
    env["PGPASSWORD"] = settings.DATABASE_PASSWORD
    return env


def _restore_dump_sync(dump_path: str) -> None:
    cmd = [
        "pg_restore",
        "-h",
        settings.DATABASE_HOST,
        "-p",
        str(settings.DATABASE_PORT),
        "-U",
        settings.DATABASE_USER,
        "-d",
        settings.DATABASE_NAME,
        "--data-only",
        "--disable-triggers",
        "--no-owner",
        "--no-acl",
        dump_path,
    ]
    result = subprocess.run(cmd, env=_pg_env(), capture_output=True, text=True)
    if result.returncode != 0:
        combined = f"{result.stdout}\n{result.stderr}".strip()
        # pg_restore may emit warnings on duplicate constraints; treat empty DB restore as success
        if "already exists" not in combined.lower() and "errors ignored on restore" not in combined.lower():
            raise RuntimeError(f"pg_restore failed: {combined}")


async def restore_seed_bundle(db: AsyncSession) -> dict[str, int | bool]:
    """Load pre-built pg_dump bundle when present or downloadable."""
    if not bundle_is_ready():
        downloaded = await asyncio.to_thread(download_seed_bundle)
        if downloaded is None and not bundle_is_ready():
            return {"restored": False, "reason": "no_bundle"}

    manifest = read_manifest()
    if manifest is None:
        raise RuntimeError("Seed bundle missing manifest.json")

    if not manifest.matches_current_config():
        logger.warning(
            "Seed bundle config mismatch (built with chunk=%s overlap=%s model=%s)",
            manifest.rag_chunk_size,
            manifest.rag_chunk_overlap,
            manifest.embedding_model_id,
        )

    if not _pg_restore_available():
        raise RuntimeError(
            "pg_restore not found — install postgresql-client (Docker API image includes it)"
        )

    dump_path = bundle_extract_dir() / DUMP_FILENAME
    logger.info(
        "Restoring RAG seed bundle (%d episodes, %d chunks)...",
        manifest.episodes,
        manifest.chunks,
    )
    await asyncio.to_thread(_restore_dump_sync, str(dump_path))

    episodes = await db.execute(select(func.count()).select_from(Episode))
    chunks = await db.execute(select(func.count()).select_from(TranscriptChunk))
    topics = await db.execute(select(func.count()).select_from(EpisodeTopic))

    return {
        "restored": True,
        "episodes": int(episodes.scalar_one()),
        "chunks": int(chunks.scalar_one()),
        "topics": int(topics.scalar_one()),
    }
