from datetime import date, datetime
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Column, Date, Index, Text, UniqueConstraint
from sqlmodel import Field, Relationship

from app.models.base import BaseUUIDModel

if TYPE_CHECKING:
    from app.models.episode_topic import EpisodeTopic
    from app.models.transcript_chunk import TranscriptChunk


class Episode(BaseUUIDModel, table=True):
    __tablename__ = "episodes"
    __table_args__ = (
        UniqueConstraint("slug", name="uq_episodes_slug"),
        Index("ix_episodes_publish_date", "publish_date"),
        Index("ix_episodes_guest", "guest"),
    )

    slug: str = Field(max_length=120, index=True)
    guest: str = Field(max_length=255)
    title: str = Field(max_length=500)
    description: str | None = Field(default=None, sa_column=Column(Text, nullable=True))
    publish_date: date | None = Field(default=None, sa_type=Date())
    youtube_url: str | None = Field(default=None, max_length=500)
    video_id: str | None = Field(default=None, max_length=64)
    duration_seconds: int | None = Field(default=None)
    duration: str | None = Field(default=None, max_length=64)
    view_count: int | None = Field(default=None)
    channel: str | None = Field(default=None, max_length=255)
    source_path: str = Field(max_length=500)

    topics: list["EpisodeTopic"] = Relationship(
        back_populates="episode",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    chunks: list["TranscriptChunk"] = Relationship(
        back_populates="episode",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
