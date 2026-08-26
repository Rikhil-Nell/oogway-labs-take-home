from uuid import UUID

from fastapi import HTTPException, status
from sqlalchemy import select
from sqlmodel.ext.asyncio.session import AsyncSession

from app.controllers.session_controller import get_session
from app.models.artifact import Artifact
from app.models.user import User
from app.schemas.artifact import ArtifactCreate


async def create_artifact(
    session_id: UUID,
    payload: ArtifactCreate,
    user: User,
    db: AsyncSession,
) -> Artifact:
    await get_session(session_id, user, db)
    artifact = Artifact(
        session_id=session_id,
        title=payload.title,
        format=payload.format.value,
        content=payload.content,
    )
    db.add(artifact)
    await db.flush()
    await db.refresh(artifact)
    return artifact


async def list_artifacts(
    session_id: UUID,
    user: User,
    db: AsyncSession,
) -> list[Artifact]:
    await get_session(session_id, user, db)
    result = await db.execute(
        select(Artifact)
        .where(Artifact.session_id == session_id)
        .order_by(Artifact.created_at.desc())
    )
    return list(result.scalars().all())


async def get_artifact(
    artifact_id: UUID,
    user: User,
    db: AsyncSession,
) -> Artifact:
    artifact = await db.get(Artifact, artifact_id)
    if not artifact:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Artifact not found")
    await get_session(artifact.session_id, user, db)
    return artifact
