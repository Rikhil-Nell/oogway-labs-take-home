"""Authenticated streaming chat endpoint."""

from __future__ import annotations

from uuid import UUID

from fastapi import APIRouter, Depends
from fastapi.responses import StreamingResponse
from sqlmodel.ext.asyncio.session import AsyncSession

from app.controllers import chat_controller, session_controller
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.session import ChatRequest

router = APIRouter(prefix="/sessions", tags=["chat"])


@router.post("/{session_id}/chat")
async def chat(
    session_id: UUID,
    payload: ChatRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> StreamingResponse:
    # Validate ownership before opening the stream so 404 remains a normal JSON response.
    await session_controller.get_session(session_id, user, db)
    return StreamingResponse(
        chat_controller.stream_session_chat(
            session_id=session_id,
            payload=payload,
            user=user,
            db=db,
        ),
        media_type="text/event-stream",
        headers={
            "Cache-Control": "no-cache",
            "X-Accel-Buffering": "no",
        },
    )
