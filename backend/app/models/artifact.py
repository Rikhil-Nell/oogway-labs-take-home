from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import Column, Text
from sqlmodel import Field, Relationship

from app.models.base import BaseUUIDModel

if TYPE_CHECKING:
    from app.models.session import Session


class Artifact(BaseUUIDModel, table=True):
    __tablename__ = "artifacts"

    session_id: UUID = Field(foreign_key="sessions.id", index=True)
    title: str = Field(max_length=255)
    format: str = Field(default="markdown", max_length=20)
    content: str = Field(sa_column=Column(Text, nullable=False))

    session: "Session" = Relationship(back_populates="artifacts")
