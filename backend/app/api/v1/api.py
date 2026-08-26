"""API v1 — aggregates all routers."""

from fastapi import APIRouter

from app.api.v1.routers import artifacts, auth, chat, config, rag, sessions

router = APIRouter()
router.include_router(auth.router)
router.include_router(sessions.router)
router.include_router(chat.router)
router.include_router(artifacts.router)
router.include_router(config.router)
router.include_router(rag.router)
