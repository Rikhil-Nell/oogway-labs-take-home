"""RAG HTTP layer."""

from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.security import get_current_user
from app.db.database import get_db
from app.models.user import User
from app.rag.ingest_state import get_ingest_state
from app.rag.tools import filter_episodes, rag_status, search_transcript_chunks
from app.schemas.rag import (
    ChunkSearchRequest,
    EpisodeFilterRequest,
    EpisodeSummary,
    ChunkHit,
    RagStatusResponse,
)

router = APIRouter(prefix="/rag", tags=["rag"])


@router.get("/status", response_model=RagStatusResponse)
async def get_rag_status(db: AsyncSession = Depends(get_db)):
    counts = await rag_status(db)
    ingest = get_ingest_state()
    ready = counts["episodes"] > 0 and counts["chunks"] > 0
    return RagStatusResponse(
        **counts,
        ready=ready,
        phase=ingest.phase.value,
        message=ingest.message,
        episodes_done=ingest.episodes_done,
        episodes_total=ingest.episodes_total,
        error=ingest.error,
    )


@router.post("/episodes/filter", response_model=list[EpisodeSummary])
async def post_filter_episodes(
    payload: EpisodeFilterRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await filter_episodes(
        db,
        topics=payload.topics,
        guest=payload.guest,
        published_after=payload.published_after,
        published_before=payload.published_before,
        search=payload.search,
        limit=payload.limit,
    )


@router.post("/chunks/search", response_model=list[ChunkHit])
async def post_search_chunks(
    payload: ChunkSearchRequest,
    user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    return await search_transcript_chunks(
        db,
        query=payload.query,
        episode_ids=payload.episode_ids,
        limit=payload.limit,
        min_score=payload.min_score,
    )
