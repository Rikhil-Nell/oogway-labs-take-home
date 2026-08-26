"""Chat streaming controller."""

from __future__ import annotations

import json
import math
from collections.abc import AsyncIterator
from uuid import UUID

from sqlmodel.ext.asyncio.session import AsyncSession

from app.agents.orchestrator import AgentEvent, run_conversation
from app.controllers.session_controller import get_session
from app.models.user import User
from app.schemas.session import ChatRequest


def _json_safe(value: object) -> object:
    """Recursively coerce values so SSE payloads are strict JSON."""
    if isinstance(value, float):
        if math.isnan(value) or math.isinf(value):
            return 0.0
        return value
    if isinstance(value, dict):
        return {key: _json_safe(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_json_safe(item) for item in value]
    return value


def encode_sse(event: AgentEvent) -> str:
    payload = _json_safe(event.data)
    return f"event: {event.event}\ndata: {json.dumps(payload, default=str, allow_nan=False)}\n\n"


async def stream_session_chat(
    *,
    session_id: UUID,
    payload: ChatRequest,
    user: User,
    db: AsyncSession,
) -> AsyncIterator[str]:
    session = await get_session(session_id, user, db)
    try:
        async for event in run_conversation(
            session=session,
            user=user,
            db=db,
            content=payload.content,
            mode=payload.mode,
        ):
            yield encode_sse(event)
    except Exception:
        await db.rollback()
        raise
