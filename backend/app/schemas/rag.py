"""RAG API schemas and agent tool payloads."""

from datetime import date
from uuid import UUID

from pydantic import BaseModel, Field


class EpisodeFilterRequest(BaseModel):
    topics: list[str] | None = None
    guest: str | None = None
    published_after: date | None = None
    published_before: date | None = None
    search: str | None = None
    limit: int = Field(default=50, ge=1, le=200)


class EpisodeSummary(BaseModel):
    id: UUID
    slug: str
    guest: str
    title: str
    description: str | None
    publish_date: date | None
    youtube_url: str | None
    topics: list[str] = Field(default_factory=list)


class ChunkSearchRequest(BaseModel):
    query: str = Field(min_length=1)
    episode_ids: list[UUID] | None = None
    limit: int = Field(default=12, ge=1, le=20)
    min_score: float | None = Field(default=None, ge=0.0, le=1.0)


class ChunkHit(BaseModel):
    chunk_id: UUID
    episode_id: UUID
    chunk_index: int
    text: str
    score: float
    guest: str
    title: str
    youtube_url: str | None
    publish_date: date | None
    slug: str


class RagStatusResponse(BaseModel):
    episodes: int
    chunks: int
    topics: int
    ready: bool
    phase: str = "idle"
    message: str = ""
    episodes_done: int = 0
    episodes_total: int = 0
    error: str | None = None
