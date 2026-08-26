from typing import TYPE_CHECKING, Any

from sqlalchemy import Column
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, Relationship

from app.models.base import BaseUUIDModel

if TYPE_CHECKING:
    from app.models.message import Message


class Session(BaseUUIDModel, table=True):
    __tablename__ = "sessions"

    title: str | None = Field(default=None, max_length=255)
    client_metadata: dict[str, Any] | None = Field(
        default=None,
        sa_column=Column(JSONB, nullable=True),
    )

    messages: list["Message"] = Relationship(back_populates="session")
