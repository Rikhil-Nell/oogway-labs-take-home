"""Jina embedding wrapper for retrieval (query vs document prompts)."""

from __future__ import annotations

import logging
from functools import lru_cache
from pathlib import Path
from typing import Literal

import numpy as np
import torch
from sentence_transformers import SentenceTransformer

from app.core.config import settings

logger = logging.getLogger(__name__)

EmbedKind = Literal["query", "document"]


def _resolve_model_source() -> str:
    local_path = settings.embedding_model_path_resolved
    if local_path.is_dir() and any(local_path.iterdir()):
        logger.info("Loading embedding model from local path: %s", local_path)
        return str(local_path)
    logger.info("Loading embedding model from HuggingFace hub: %s", settings.EMBEDDING_MODEL_ID)
    return settings.EMBEDDING_MODEL_ID


def _resolve_device() -> str:
    configured = settings.EMBEDDING_DEVICE.strip().lower()
    if configured in {"", "auto"}:
        return "cuda" if torch.cuda.is_available() else "cpu"
    if configured == "cuda" and not torch.cuda.is_available():
        logger.warning("EMBEDDING_DEVICE=cuda requested but CUDA unavailable — using CPU")
        return "cpu"
    return configured


@lru_cache(maxsize=1)
def get_embedding_model() -> SentenceTransformer:
    """Lazy-load the Jina embedding model (CUDA when available)."""
    device = _resolve_device()
    if device == "cpu":
        threads = settings.INGEST_TORCH_THREADS
        if threads > 0:
            torch.set_num_threads(threads)
            try:
                torch.set_num_interop_threads(max(1, threads // 2))
            except RuntimeError:
                pass

    dtype = torch.float32 if device == "cpu" else torch.bfloat16
    logger.info("Loading embedding model on device=%s", device)

    model = SentenceTransformer(
        _resolve_model_source(),
        trust_remote_code=True,
        device=device,
        model_kwargs={"dtype": dtype},
    )
    return model


def _encode(texts: list[str], kind: EmbedKind) -> np.ndarray:
    if not texts:
        return np.empty((0, settings.EMBEDDING_DIMENSION), dtype=np.float32)

    model = get_embedding_model()
    prompt_name = "query" if kind == "query" else "document"
    vectors = model.encode(
        sentences=texts,
        task="retrieval",
        prompt_name=prompt_name,
        batch_size=settings.INGEST_EMBED_BATCH_SIZE,
        convert_to_numpy=True,
        normalize_embeddings=True,
        show_progress_bar=False,
    )
    return np.asarray(vectors, dtype=np.float32)


def embed_query(text: str) -> np.ndarray:
    return _encode([text], "query")[0]


def embed_documents(texts: list[str]) -> np.ndarray:
    return _encode(texts, "document")


def embedding_model_ready() -> bool:
    path = settings.embedding_model_path_resolved
    if path.is_dir() and any(path.iterdir()):
        return True
    # Hub fallback may still work if cached elsewhere
    return False
