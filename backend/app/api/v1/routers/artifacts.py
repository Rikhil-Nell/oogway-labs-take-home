from uuid import UUID

from fastapi import APIRouter, Depends, status
from sqlmodel.ext.asyncio.session import AsyncSession

from app.controllers import artifact_controller
from app.core.security import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.schemas.artifact import ArtifactCreate, ArtifactRead

router = APIRouter(tags=["artifacts"])


@router.get("/sessions/{session_id}/artifacts", response_model=list[ArtifactRead])
async def list_artifacts(
    session_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> list[ArtifactRead]:
    artifacts = await artifact_controller.list_artifacts(session_id, user, db)
    return [ArtifactRead.model_validate(artifact) for artifact in artifacts]


@router.post(
    "/sessions/{session_id}/artifacts",
    response_model=ArtifactRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_artifact(
    session_id: UUID,
    payload: ArtifactCreate,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ArtifactRead:
    artifact = await artifact_controller.create_artifact(session_id, payload, user, db)
    return ArtifactRead.model_validate(artifact)


@router.get("/artifacts/{artifact_id}", response_model=ArtifactRead)
async def get_artifact(
    artifact_id: UUID,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> ArtifactRead:
    artifact = await artifact_controller.get_artifact(artifact_id, user, db)
    return ArtifactRead.model_validate(artifact)
