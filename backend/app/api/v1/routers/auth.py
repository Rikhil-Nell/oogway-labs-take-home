"""Auth router — thin HTTP layer."""

from fastapi import APIRouter, Depends, Request, Response, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.controllers import auth_controller
from app.core.rate_limit import AUTH_LOGIN_LIMIT, AUTH_REGISTER_LIMIT, limiter
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.auth import (
    AuthStatusResponse,
    LoginRequest,
    RegisterRequest,
    UserProfile,
)

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post("/register", response_model=UserProfile, status_code=status.HTTP_201_CREATED)
@limiter.limit(AUTH_REGISTER_LIMIT)
async def register(
    request: Request,
    payload: RegisterRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    user = await auth_controller.register_user(payload, db)
    await auth_controller.issue_tokens(user, response, db)
    return UserProfile.model_validate(user)


@router.post("/login", response_model=UserProfile)
@limiter.limit(AUTH_LOGIN_LIMIT)
async def login(
    request: Request,
    payload: LoginRequest,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    user = await auth_controller.login_user(payload, response, db)
    return UserProfile.model_validate(user)


@router.get("/me", response_model=UserProfile)
async def get_me(user: User = Depends(get_current_user)):
    return UserProfile.model_validate(user)


@router.post("/refresh", response_model=AuthStatusResponse)
async def refresh_token(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    refresh_token_value = request.cookies.get("refresh_token")
    user = await auth_controller.handle_refresh(refresh_token_value, response, db)
    return AuthStatusResponse(status="ok", user_id=user.id)


@router.post("/logout", response_model=AuthStatusResponse)
async def logout(
    request: Request,
    response: Response,
    db: AsyncSession = Depends(get_db),
):
    refresh_token_value = request.cookies.get("refresh_token")
    await auth_controller.handle_logout(refresh_token_value, response, db)
    return AuthStatusResponse(status="logged_out")
