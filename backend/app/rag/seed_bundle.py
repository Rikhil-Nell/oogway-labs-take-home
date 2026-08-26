"""Pre-built RAG seed bundle — download, validate, build."""

from __future__ import annotations

import json
import logging
import shutil
import subprocess
import tarfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from app.core.config import settings

logger = logging.getLogger(__name__)

BUNDLE_VERSION = 1
DUMP_FILENAME = "rag_data.dump"
MANIFEST_FILENAME = "manifest.json"
RAG_TABLES = ("episodes", "episode_topics", "transcript_chunks")


@dataclass(frozen=True)
class SeedManifest:
    version: int
    built_at: str
    episodes: int
    chunks: int
    topics: int
    rag_chunk_size: int
    rag_chunk_overlap: int
    embedding_model_id: str
    embedding_dimension: int
    corpus_repo: str

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> SeedManifest:
        return cls(
            version=int(data["version"]),
            built_at=str(data["built_at"]),
            episodes=int(data["episodes"]),
            chunks=int(data["chunks"]),
            topics=int(data["topics"]),
            rag_chunk_size=int(data["rag_chunk_size"]),
            rag_chunk_overlap=int(data["rag_chunk_overlap"]),
            embedding_model_id=str(data["embedding_model_id"]),
            embedding_dimension=int(data["embedding_dimension"]),
            corpus_repo=str(data.get("corpus_repo", "ChatPRD/lennys-podcast-transcripts")),
        )

    def matches_current_config(self) -> bool:
        return (
            self.rag_chunk_size == settings.RAG_CHUNK_SIZE
            and self.rag_chunk_overlap == settings.RAG_CHUNK_OVERLAP
            and self.embedding_model_id == settings.EMBEDDING_MODEL_ID
            and self.embedding_dimension == settings.EMBEDDING_DIMENSION
        )


def bundle_archive_path() -> Path:
    return settings.seed_bundle_dir_resolved / settings.SEED_BUNDLE_FILENAME


def bundle_extract_dir() -> Path:
    stem = Path(settings.SEED_BUNDLE_FILENAME).name.removesuffix(".tar.gz")
    return settings.seed_bundle_dir_resolved / stem


def bundle_is_ready() -> bool:
    root = bundle_extract_dir()
    return (root / MANIFEST_FILENAME).is_file() and (root / DUMP_FILENAME).is_file()


def read_manifest(root: Path | None = None) -> SeedManifest | None:
    manifest_path = (root or bundle_extract_dir()) / MANIFEST_FILENAME
    if not manifest_path.is_file():
        return None
    data = json.loads(manifest_path.read_text(encoding="utf-8"))
    return SeedManifest.from_dict(data)


def _pg_env() -> dict[str, str]:
    import os

    env = os.environ.copy()
    env["PGPASSWORD"] = settings.DATABASE_PASSWORD
    return env


def _pg_dump_base_args() -> list[str]:
    return [
        "pg_dump",
        "-h",
        settings.DATABASE_HOST,
        "-p",
        str(settings.DATABASE_PORT),
        "-U",
        settings.DATABASE_USER,
        "-d",
        settings.DATABASE_NAME,
        "--no-owner",
        "--no-acl",
    ]


def _write_pg_dump(dump_path: Path, table_args: list[str]) -> None:
    if shutil.which("pg_dump"):
        cmd = [
            *_pg_dump_base_args(),
            "-Fc",
            "--data-only",
            *table_args,
            "-f",
            str(dump_path),
        ]
        subprocess.run(cmd, env=_pg_env(), check=True)
        return

    if not shutil.which("docker"):
        raise RuntimeError("Neither pg_dump nor Docker is available to build the seed bundle")

    # Evaluator-friendly Windows fallback: use pg_dump already present in the DB image.
    repo_root = Path(__file__).resolve().parents[3]
    cmd = [
        "docker",
        "compose",
        "exec",
        "-T",
        "db",
        "pg_dump",
        "-U",
        settings.DATABASE_USER,
        "-d",
        settings.DATABASE_NAME,
        "--no-owner",
        "--no-acl",
        "-Fc",
        "--data-only",
        *table_args,
    ]
    with dump_path.open("wb") as output:
        result = subprocess.run(
            cmd,
            cwd=repo_root,
            stdout=output,
            stderr=subprocess.PIPE,
            check=False,
        )
    if result.returncode != 0:
        raise RuntimeError(
            f"Docker pg_dump failed: {result.stderr.decode(errors='replace').strip()}"
        )


def build_seed_bundle(
    *,
    output_path: Path | None = None,
    episodes: int,
    chunks: int,
    topics: int,
) -> Path:
    """Export RAG tables with pg_dump and pack manifest + dump into .tar.gz."""
    archive = output_path or bundle_archive_path()
    archive.parent.mkdir(parents=True, exist_ok=True)

    staging = archive.parent / ".seed-build"
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    dump_path = staging / DUMP_FILENAME
    manifest = {
        "version": BUNDLE_VERSION,
        "built_at": datetime.now(UTC).isoformat(),
        "episodes": episodes,
        "chunks": chunks,
        "topics": topics,
        "rag_chunk_size": settings.RAG_CHUNK_SIZE,
        "rag_chunk_overlap": settings.RAG_CHUNK_OVERLAP,
        "embedding_model_id": settings.EMBEDDING_MODEL_ID,
        "embedding_dimension": settings.EMBEDDING_DIMENSION,
        "corpus_repo": "ChatPRD/lennys-podcast-transcripts",
    }
    (staging / MANIFEST_FILENAME).write_text(json.dumps(manifest, indent=2), encoding="utf-8")

    table_args = [f"--table={table}" for table in RAG_TABLES]
    logger.info("Running pg_dump for RAG tables...")
    _write_pg_dump(dump_path, table_args)

    if archive.exists():
        archive.unlink()

    bundle_name = Path(settings.SEED_BUNDLE_FILENAME).name.removesuffix(".tar.gz")
    with tarfile.open(archive, "w:gz") as tar:
        tar.add(staging / MANIFEST_FILENAME, arcname=f"{bundle_name}/{MANIFEST_FILENAME}")
        tar.add(staging / DUMP_FILENAME, arcname=f"{bundle_name}/{DUMP_FILENAME}")

    shutil.rmtree(staging)
    logger.info("Seed bundle written to %s (%.1f MB)", archive, archive.stat().st_size / (1024 * 1024))
    return archive


def extract_seed_bundle(archive_path: Path | None = None) -> Path:
    archive = archive_path or bundle_archive_path()
    if not archive.is_file():
        raise FileNotFoundError(f"Seed bundle not found: {archive}")

    extract_root = bundle_extract_dir()
    if extract_root.exists():
        shutil.rmtree(extract_root)

    with tarfile.open(archive, "r:gz") as tar:
        tar.extractall(path=settings.seed_bundle_dir_resolved)

    # Normalize nested folder name from tarball
    members = list(settings.seed_bundle_dir_resolved.iterdir())
    nested = [p for p in members if p.is_dir() and (p / MANIFEST_FILENAME).is_file()]
    if nested and nested[0] != extract_root:
        if extract_root.exists():
            shutil.rmtree(extract_root)
        nested[0].rename(extract_root)

    if not bundle_is_ready():
        raise RuntimeError(f"Invalid seed bundle layout under {settings.seed_bundle_dir_resolved}")

    return extract_root


def download_seed_bundle(*, force: bool = False) -> Path | None:
    """Download pre-built seed tarball when configured (HF repo or direct URL)."""
    archive = bundle_archive_path()
    if bundle_is_ready() and not force:
        logger.info("Seed bundle already extracted at %s", bundle_extract_dir())
        return archive

    if archive.exists() and not force:
        extract_seed_bundle(archive)
        return archive

    if settings.SEED_BUNDLE_URL:
        import httpx

        archive.parent.mkdir(parents=True, exist_ok=True)
        logger.info("Downloading seed bundle from %s", settings.SEED_BUNDLE_URL)
        with httpx.Client(timeout=600.0, follow_redirects=True) as client:
            with client.stream("GET", settings.SEED_BUNDLE_URL) as response:
                response.raise_for_status()
                with archive.open("wb") as handle:
                    for chunk in response.iter_bytes(chunk_size=1024 * 1024):
                        handle.write(chunk)
        extract_seed_bundle(archive)
        return archive

    if settings.SEED_BUNDLE_HF_REPO:
        try:
            from huggingface_hub import hf_hub_download
        except ImportError as exc:
            raise RuntimeError(
                "huggingface_hub required to download seed bundle — run scripts/sync-backend.ps1"
            ) from exc

        archive.parent.mkdir(parents=True, exist_ok=True)
        logger.info(
            "Downloading seed bundle %s from HuggingFace repo %s",
            settings.SEED_BUNDLE_FILENAME,
            settings.SEED_BUNDLE_HF_REPO,
        )
        downloaded = hf_hub_download(
            repo_id=settings.SEED_BUNDLE_HF_REPO,
            filename=settings.SEED_BUNDLE_FILENAME,
            local_dir=str(archive.parent),
        )
        downloaded_path = Path(downloaded)
        if downloaded_path != archive and downloaded_path.exists():
            if archive.exists():
                archive.unlink()
            downloaded_path.rename(archive)
        extract_seed_bundle(archive)
        return archive

    logger.info("No seed bundle source configured (SEED_BUNDLE_URL / SEED_BUNDLE_HF_REPO)")
    return None
