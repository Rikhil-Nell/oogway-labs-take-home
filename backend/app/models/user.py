from typing import TYPE_CHECKING

from sqlmodel import Field, Relationship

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
    is_active: bool = Field(default=True)

    refresh_tokens: list["RefreshToken"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
    sessions: list["Session"] = Relationship(
        back_populates="user",
        sa_relationship_kwargs={"cascade": "all, delete-orphan"},
    )
