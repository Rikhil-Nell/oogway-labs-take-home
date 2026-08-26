from datetime import datetime
from enum import StrEnum
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class ArtifactFormat(StrEnum):
    MARKDOWN = "markdown"
    HTML = "html"


class ArtifactCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    format: ArtifactFormat = ArtifactFormat.MARKDOWN
    content: str = Field(min_length=1, max_length=200_000)


class ArtifactRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    session_id: UUID
    title: str
    format: ArtifactFormat
    content: str
    created_at: datetime
    updated_at: datetime | None
