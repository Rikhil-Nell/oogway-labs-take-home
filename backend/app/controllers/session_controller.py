from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.message import Message
from app.models.session import Session
from app.schemas.session import SessionCreate


async def create_session(payload: SessionCreate, db: AsyncSession) -> Session:
    session = Session(
        title=payload.title,
        client_metadata=payload.client_metadata,
    )
    db.add(session)
    await db.flush()
    await db.refresh(session)
    return session


async def get_session(session_id: UUID, db: AsyncSession) -> Session:
    session = await db.get(Session, session_id)
    if not session:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    return session


async def list_session_messages(session_id: UUID, db: AsyncSession) -> list[Message]:
    await get_session(session_id, db)
    result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at.asc())
    )
    return list(result.scalars().all())
