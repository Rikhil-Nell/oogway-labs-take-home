"""Download and extract Lenny transcript corpus (no git required)."""

from __future__ import annotations

import io
import logging
import zipfile
from pathlib import Path

import httpx

logger = logging.getLogger(__name__)

GITHUB_ZIP_URL = "https://github.com/ChatPRD/lennys-podcast-transcripts/archive/refs/heads/main.zip"


def corpus_is_ready(repo_dir: Path) -> bool:
    episodes_dir = repo_dir / "episodes"
    index_dir = repo_dir / "index"
    return episodes_dir.is_dir() and index_dir.is_dir() and any(episodes_dir.iterdir())


def ensure_corpus(repo_dir: Path, zip_url: str = GITHUB_ZIP_URL) -> Path:
    repo_dir = repo_dir.resolve()
    if corpus_is_ready(repo_dir):
        logger.info("Transcript corpus already present at %s", repo_dir)
        return repo_dir

    repo_dir.parent.mkdir(parents=True, exist_ok=True)
    logger.info("Downloading transcript corpus from %s", zip_url)

    with httpx.Client(timeout=120.0, follow_redirects=True) as client:
        response = client.get(zip_url)
        response.raise_for_status()
        payload = response.content

    with zipfile.ZipFile(io.BytesIO(payload)) as archive:
        root_prefix = None
        for name in archive.namelist():
            if "/" in name:
                root_prefix = name.split("/")[0]
                break

        if not root_prefix:
            raise RuntimeError("Unexpected corpus archive layout")

        extract_root = repo_dir.parent / root_prefix
        if extract_root.exists():
            import shutil

            shutil.rmtree(extract_root)

        archive.extractall(repo_dir.parent)

        if extract_root != repo_dir:
            if repo_dir.exists():
                import shutil

                shutil.rmtree(repo_dir)
            extract_root.rename(repo_dir)

    if not corpus_is_ready(repo_dir):
        raise RuntimeError(f"Corpus download failed — missing episodes/index in {repo_dir}")

    logger.info("Transcript corpus ready at %s", repo_dir)
    return repo_dir
