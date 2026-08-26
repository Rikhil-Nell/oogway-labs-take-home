"""Users and auth request/response schemas."""

import datetime
import uuid

from pydantic import BaseModel, ConfigDict, Field

from app.core.config import LLMProvider


class RegisterRequest(BaseModel):
    username: str = Field(min_length=3, max_length=50, pattern=r"^[a-zA-Z0-9_@.-]+$")
    password: str = Field(min_length=8, max_length=128)
    display_name: str | None = Field(default=None, max_length=100)


class LoginRequest(BaseModel):
    username: str = Field(min_length=1, max_length=50)
    password: str = Field(min_length=1, max_length=128)


class LlmProviderUpdate(BaseModel):
    provider: LLMProvider


class UserProfile(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    email: str | None
    display_name: str | None
    is_active: bool
    created_at: datetime.datetime
    llm_provider: LLMProvider
    llm_model: str
    preferred_llm_provider: LLMProvider | None = None


class AuthStatusResponse(BaseModel):
    status: str
    user_id: uuid.UUID | None = None
