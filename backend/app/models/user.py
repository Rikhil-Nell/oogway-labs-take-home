from typing import TYPE_CHECKING

from sqlalchemy import Column, String
from sqlalchemy.dialects.postgresql import JSONB
from sqlmodel import Field, Relationship

from app.core.config import LLMProvider
from app.models.base import BaseUUIDModel

if TYPE_CHECKING:
    from app.models.refresh_token import RefreshToken
    from app.models.session import Session


class User(BaseUUIDModel, table=True):
    __tablename__ = "users"

    username: str = Field(max_length=50, unique=True, index=True)
    password_hash: str = Field(max_length=255)
    email: str | None = Field(default=None, max_length=320, unique=True, index=True)
    display_name: str | None = Field(default=None, max_length=100)
    memory_notes: list[str] = Field(
        default_factory=list,
        sa_column=Column(JSONB, nullable=False, server_default="[]"),
    )
    is_active: bool = Field(default=True)
    preferred_llm_provider: LLMProvider | None = Field(
        default=None,
        sa_column=Column(String(20), nullable=True),
    )

    refresh_tokens: list["RefreshToken"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    sessions: list["Session"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
