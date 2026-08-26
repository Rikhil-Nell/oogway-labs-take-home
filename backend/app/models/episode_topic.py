from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import UniqueConstraint
from sqlmodel import Field, Relationship, SQLModel

if TYPE_CHECKING:
    from app.models.episode import Episode


class EpisodeTopic(SQLModel, table=True):
    __tablename__ = "episode_topics"
    __table_args__ = (
        UniqueConstraint("episode_id", "topic_slug", name="uq_episode_topics_pair"),
    )

    episode_id: UUID = Field(foreign_key="episodes.id", primary_key=True)
    topic_slug: str = Field(max_length=120, primary_key=True, index=True)

    episode: "Episode" = Relationship(back_populates="topics")
