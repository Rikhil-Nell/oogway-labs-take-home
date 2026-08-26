"""Chat streaming controller."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.agents.orchestrator import AgentEvent, run_conversation
from app.controllers.session_controller import get_session
from app.models.user import User
from app.schemas.session import ChatRequest


def encode_sse(event: AgentEvent) -> str:
    return f"event: {event.event}\ndata: {json.dumps(event.data, default=str)}\n\n"


async def stream_session_chat(
    *,
    session_id: UUID,
    payload: ChatRequest,
    user: User,
    db: AsyncSession,
) -> AsyncIterator[str]:
    session = await get_session(session_id, user, db)
    async for event in run_conversation(
        session=session,
        user=user,
        db=db,
        content=payload.content,
        mode=payload.mode,
    ):
        yield encode_sse(event)
