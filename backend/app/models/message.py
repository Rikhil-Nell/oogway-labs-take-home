from typing import TYPE_CHECKING
from uuid import UUID

from sqlmodel import Field, Relationship

from app.models.base import BaseUUIDModel

if TYPE_CHECKING:
    from app.models.session import Session


class Message(BaseUUIDModel, table=True):
    __tablename__ = "messages"

    session_id: UUID = Field(foreign_key="sessions.id", index=True)
    role: str = Field(max_length=20)
    content: str

    session: "Session" = Relationship(back_populates="messages")
