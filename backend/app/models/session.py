from typing import TYPE_CHECKING, Any
from uuid import UUID

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, Relationship

from app.models.base import BaseUUIDModel

if TYPE_CHECKING:
    from app.models.artifact import Artifact
    from app.models.message import Message
    from app.models.user import User


class Session(BaseUUIDModel, table=True):
    __tablename__ = "sessions"

    user_id: UUID = Field(foreign_key="users.id", index=True)
    title: str | None = Field(default=None, max_length=255)
    client_metadata: dict[str, Any] | None = Field(
        default=None,
        sa_column=Column(JSONB, nullable=True),
    )

    user: "User" = Relationship(back_populates="sessions")
    messages: list["Message"] = Relationship(
        back_populates="session",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    artifacts: list["Artifact"] = Relationship(
        back_populates="session",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
