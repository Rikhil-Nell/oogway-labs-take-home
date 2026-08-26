from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.models.message import Message
from app.models.session import Session
from app.models.user import User
from app.schemas.session import SessionCreate


async def create_session(
    payload: SessionCreate,
    user: User,
    db: AsyncSession,
) -> Session:
    session = Session(
        user_id=user.id,
        title=payload.title,
        client_metadata=payload.client_metadata,
    )
    db.add(session)
    await db.flush()
    await db.refresh(session)
    return session


async def get_session(session_id: UUID, user: User, db: AsyncSession) -> Session:
    session = await db.get(Session, session_id)
    if not session or session.user_id != user.id:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found",
        )
    return session


async def list_sessions(user: User, db: AsyncSession) -> list[Session]:
    result = await db.execute(
        select(Session)
        .where(Session.user_id == user.id)
        .order_by(Session.updated_at.desc().nullslast(), Session.created_at.desc())
    )
    return list(result.scalars().all())


async def delete_session(session_id: UUID, user: User, db: AsyncSession) -> None:
    session = await get_session(session_id, user, db)
    await db.delete(session)
    await db.flush()


async def list_session_messages(
    session_id: UUID,
    user: User,
    db: AsyncSession,
) -> list[Message]:
    await get_session(session_id, user, db)
    result = await db.execute(
        select(Message)
        .where(Message.session_id == session_id)
        .order_by(Message.created_at.asc())
    )
    return list(result.scalars().all())
