from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator


class ChatMode(StrEnum):
    CHAT = "chat"
    SHIP30 = "ship30"
    ARTIFACT = "artifact"


class ChatRequest(BaseModel):
    content: str = Field(min_length=1, max_length=20_000)
    mode: ChatMode = ChatMode.CHAT


class CitationRef(BaseModel):
    chunk_id: UUID
    episode_id: UUID
    guest: str
    title: str
    youtube_url: str | None = None
    excerpt: str
    score: float

    @field_validator("chunk_id", "episode_id", mode="before")
    @classmethod
    def _coerce_uuid(cls, value: object) -> object:
        if isinstance(value, UUID):
            return value
        return UUID(str(value))


class SessionCreate(BaseModel):
    title: str | None = None
    client_metadata: dict[str, Any] | None = None


class SessionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    title: str | None
    client_metadata: dict[str, Any] | None
    created_at: datetime
    updated_at: datetime | None


class MessageRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    role: str
    content: str
    citations: list[CitationRef] | None = None
    metadata: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime | None

    @classmethod
    def from_message(cls, message: Any) -> "MessageRead":
        citations = None
        if message.citations:
            citations = [CitationRef.model_validate(item) for item in message.citations]
        return cls(
            id=message.id,
            session_id=message.session_id,
            role=message.role,
            content=message.content,
            citations=citations,
            metadata=message.extra_data,
            created_at=message.created_at,
            updated_at=message.updated_at,
        )
