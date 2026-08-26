"""Auth controller — register, login, refresh, logout."""

from datetime import datetime, timezone

from fastapi import HTTPException, Response, status
from sqlalchemy import select, update
from sqlmodel.ext.asyncio.session import AsyncSession

from app.agents.provider import (
    model_for_provider,
    provider_is_available,
    resolve_provider,
)
from app.core.config import LLMProvider, ModeEnum, settings
from app.core.security import (
    INVALID_CREDENTIALS_MSG,
    create_access_token,
    create_refresh_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.refresh_token import RefreshToken
from app.models.user import User
from app.schemas.auth import LoginRequest, LlmProviderUpdate, RegisterRequest, UserProfile


def _cookie_kwargs(max_age: int) -> dict:
    is_secure = settings.MODE != ModeEnum.development
    kwargs = {
        "httponly": True,
        "secure": is_secure,
        "samesite": "lax",
        "max_age": max_age,
        "path": "/",
    }
    if settings.COOKIE_DOMAIN:
        kwargs["domain"] = settings.COOKIE_DOMAIN
    return kwargs


def to_user_profile(user: User) -> UserProfile:
    provider = resolve_provider(user)
    return UserProfile(
        id=user.id,
        username=user.username,
        email=user.email,
        display_name=user.display_name,
        is_active=user.is_active,
        created_at=user.created_at,
        preferred_llm_provider=user.preferred_llm_provider,
        llm_provider=provider,
        llm_model=model_for_provider(provider),
    )


async def update_llm_provider(
    user: User,
    payload: LlmProviderUpdate,
    db: AsyncSession,
) -> User:
    if payload.provider == LLMProvider.anthropic and not provider_is_available(
        LLMProvider.anthropic
    ):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Anthropic is not configured — add ANTHROPIC_API_KEY to the server environment.",
        )

    user.preferred_llm_provider = payload.provider
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


def _set_auth_cookies(response: Response, access_token: str, refresh_token: str) -> None:
    response.set_cookie(
        key="access_token",
        value=access_token,
        **_cookie_kwargs(settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60),
    )
    response.set_cookie(
        key="refresh_token",
        value=refresh_token,
        **_cookie_kwargs(settings.REFRESH_TOKEN_EXPIRE_DAYS * 86400),
    )


def _clear_auth_cookies(response: Response) -> None:
    delete_kwargs = {"path": "/"}
    if settings.COOKIE_DOMAIN:
        delete_kwargs["domain"] = settings.COOKIE_DOMAIN
    response.delete_cookie("access_token", **delete_kwargs)
    response.delete_cookie("refresh_token", **delete_kwargs)


async def register_user(payload: RegisterRequest, db: AsyncSession) -> User:
    if not settings.ALLOW_REGISTRATION:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Registration is disabled",
        )

    result = await db.execute(select(User).where(User.username == payload.username))
    if result.scalar_one_or_none():
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Username already taken",
        )

    user = User(
        username=payload.username,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name or payload.username,
    )
    db.add(user)
    await db.flush()
    await db.refresh(user)
    return user


async def login_user(
    payload: LoginRequest,
    response: Response,
    db: AsyncSession,
) -> User:
    result = await db.execute(select(User).where(User.username == payload.username))
    user = result.scalar_one_or_none()

    if not user or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS_MSG,
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail=INVALID_CREDENTIALS_MSG,
        )

    await issue_tokens(user, response, db)
    return user


async def issue_tokens(user: User, response: Response, db: AsyncSession) -> None:
    access_token = create_access_token(user.id)
    refresh_token = await create_refresh_token(user.id, db)
    _set_auth_cookies(response, access_token, refresh_token)


async def handle_refresh(
    refresh_token_value: str | None,
    response: Response,
    db: AsyncSession,
) -> User:
    if not refresh_token_value:
        raise HTTPException(status_code=401, detail="No refresh token")

    incoming_hash = hash_token(refresh_token_value)
    result = await db.execute(
        select(RefreshToken).where(RefreshToken.token_hash == incoming_hash)
    )
    token_record = result.scalar_one_or_none()

    if not token_record:
        raise HTTPException(status_code=401, detail="Invalid refresh token")

    if token_record.is_revoked:
        await db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == token_record.user_id,
                RefreshToken.is_revoked == False,  # noqa: E712
            )
            .values(is_revoked=True)
        )
        raise HTTPException(
            status_code=401,
            detail="Refresh token reuse detected — all sessions revoked",
        )

    if token_record.expires_at < datetime.now(timezone.utc):
        raise HTTPException(status_code=401, detail="Refresh token expired")

    token_record.is_revoked = True

    user = await db.get(User, token_record.user_id)
    if not user or not user.is_active:
        raise HTTPException(status_code=401, detail="User not found or inactive")

    await issue_tokens(user, response, db)
    return user


async def handle_logout(
    refresh_token_value: str | None,
    response: Response,
    db: AsyncSession,
) -> None:
    if refresh_token_value:
        incoming_hash = hash_token(refresh_token_value)
        result = await db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == incoming_hash)
        )
        token_record = result.scalar_one_or_none()
        if token_record:
            token_record.is_revoked = True

    _clear_auth_cookies(response)
