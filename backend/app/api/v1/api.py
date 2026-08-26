"""API v1 — aggregates all routers."""

from fastapi import APIRouter

from app.api.v1.routers import sessions

router = APIRouter()
router.include_router(sessions.router)
