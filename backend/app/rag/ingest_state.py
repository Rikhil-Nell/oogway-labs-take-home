"""Shared background ingest / restore progress (in-memory)."""

from __future__ import annotations

import asyncio
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from enum import StrEnum


class IngestPhase(StrEnum):
    IDLE = "idle"
    PENDING = "pending"
    DOWNLOADING_SEED = "downloading_seed"
    RESTORING = "restoring"
    DOWNLOADING_CORPUS = "downloading_corpus"
    INGESTING = "ingesting"
    READY = "ready"
    FAILED = "failed"
    SKIPPED = "skipped"


@dataclass
class IngestState:
    phase: IngestPhase = IngestPhase.IDLE
    message: str = ""
    episodes_done: int = 0
    episodes_total: int = 0
    error: str | None = None
    started_at: datetime | None = None
    finished_at: datetime | None = None

    def to_dict(self) -> dict:
        payload = asdict(self)
        payload["phase"] = self.phase.value
        if self.started_at:
            payload["started_at"] = self.started_at.isoformat()
        if self.finished_at:
            payload["finished_at"] = self.finished_at.isoformat()
        return payload


_state = IngestState()
_lock = asyncio.Lock()


def get_ingest_state() -> IngestState:
    return _state


async def set_ingest_state(**kwargs) -> IngestState:
    async with _lock:
        for key, value in kwargs.items():
            setattr(_state, key, value)
        return _state


async def mark_ingest_started(phase: IngestPhase, message: str = "") -> None:
    await set_ingest_state(
        phase=phase,
        message=message,
        error=None,
        started_at=datetime.now(UTC),
        finished_at=None,
        episodes_done=0,
        episodes_total=0,
    )


async def mark_ingest_progress(
    *,
    message: str | None = None,
    episodes_done: int | None = None,
    episodes_total: int | None = None,
    phase: IngestPhase | None = None,
) -> None:
    updates: dict = {}
    if message is not None:
        updates["message"] = message
    if episodes_done is not None:
        updates["episodes_done"] = episodes_done
    if episodes_total is not None:
        updates["episodes_total"] = episodes_total
    if phase is not None:
        updates["phase"] = phase
    if updates:
        await set_ingest_state(**updates)


async def mark_ingest_ready(*, episodes: int, message: str = "RAG corpus ready") -> None:
    await set_ingest_state(
        phase=IngestPhase.READY,
        message=message,
        episodes_done=episodes,
        episodes_total=episodes,
        finished_at=datetime.now(UTC),
        error=None,
    )


async def mark_ingest_failed(error: str) -> None:
    await set_ingest_state(
        phase=IngestPhase.FAILED,
        message="Ingest failed",
        error=error,
        finished_at=datetime.now(UTC),
    )


async def mark_ingest_skipped(message: str) -> None:
    await set_ingest_state(
        phase=IngestPhase.SKIPPED,
        message=message,
        finished_at=datetime.now(UTC),
    )
