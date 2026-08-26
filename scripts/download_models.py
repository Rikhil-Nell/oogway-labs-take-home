#!/usr/bin/env python3
"""Download local chat (GGUF) and embedding models into ./models.

Run from repo root:
    cd backend && uv sync --extra rag && uv run python ../scripts/download_models.py

Or with the shell/PowerShell wrappers in scripts/.
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
MODELS_DIR = REPO_ROOT / "models"

CHAT_REPO = "unsloth/Qwen3.5-9B-GGUF"
CHAT_FILENAME = "Qwen3.5-9B-Q4_K_M.gguf"

EMBED_REPO = "jinaai/jina-embeddings-v5-text-nano"
EMBED_DIR = MODELS_DIR / "embeddings" / "jina-embeddings-v5-text-nano"


def _require_hub():
    try:
        from huggingface_hub import hf_hub_download, snapshot_download
    except ImportError as exc:
        print(
            "huggingface_hub is required. Install with:\n"
            "  cd backend && uv sync --extra rag",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    return hf_hub_download, snapshot_download


def download_chat_model(force: bool = False) -> Path:
    hf_hub_download, _ = _require_hub()
    target = MODELS_DIR / CHAT_FILENAME

    if target.exists() and not force:
        print(f"[skip] Chat model already exists: {target}")
        return target

    MODELS_DIR.mkdir(parents=True, exist_ok=True)
    print(f"[download] {CHAT_REPO}/{CHAT_FILENAME} (~5.7 GB)...")
    path = hf_hub_download(
        repo_id=CHAT_REPO,
        filename=CHAT_FILENAME,
        local_dir=MODELS_DIR,
    )
    print(f"[done] Chat model: {path}")
    return Path(path)


def download_embedding_model(force: bool = False) -> Path:
    _, snapshot_download = _require_hub()

    if EMBED_DIR.exists() and any(EMBED_DIR.iterdir()) and not force:
        print(f"[skip] Embedding model already exists: {EMBED_DIR}")
        return EMBED_DIR

    EMBED_DIR.parent.mkdir(parents=True, exist_ok=True)
    print(f"[download] {EMBED_REPO} (Jina v5 text nano)...")
    path = snapshot_download(
        repo_id=EMBED_REPO,
        local_dir=EMBED_DIR,
    )
    print(f"[done] Embedding model: {path}")
    return Path(path)


def main() -> None:
    parser = argparse.ArgumentParser(description="Download local LLM and embedding models.")
    parser.add_argument("--chat-only", action="store_true", help="Download chat GGUF only")
    parser.add_argument("--embed-only", action="store_true", help="Download embedding model only")
    parser.add_argument("--force", action="store_true", help="Re-download even if files exist")
    args = parser.parse_args()

    download_chat = not args.embed_only
    download_embed = not args.chat_only

    print(f"Models directory: {MODELS_DIR}")

    if download_chat:
        download_chat_model(force=args.force)
    if download_embed:
        download_embedding_model(force=args.force)

    print("\nAll requested downloads complete.")
    print("Next: docker compose up (after llm service is configured) or run ingest.")


if __name__ == "__main__":
    main()
