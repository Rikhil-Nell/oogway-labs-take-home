from typing import TYPE_CHECKING, Any
from uuid import UUID

from pgvector.sqlalchemy import Vector
from sqlalchemy import Column, Index, Text, UniqueConstraint
from sqlmodel import Field, Relationship

from app.models.base import BaseUUIDModel

if TYPE_CHECKING:
    from app.models.episode import Episode


class TranscriptChunk(BaseUUIDModel, table=True):
    __tablename__ = "transcript_chunks"
    __table_args__ = (
        UniqueConstraint("episode_id", "chunk_index", name="uq_transcript_chunks_episode_idx"),
        Index("ix_transcript_chunks_episode_id", "episode_id"),
    )

    episode_id: UUID = Field(foreign_key="episodes.id", index=True)
    chunk_index: int = Field(ge=0)
    text: str = Field(sa_column=Column(Text, nullable=False))
    embedding: Any = Field(sa_column=Column(Vector(768), nullable=False))

    episode: "Episode" = Relationship(back_populates="chunks")
