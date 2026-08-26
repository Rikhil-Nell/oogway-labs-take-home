from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.core.config import settings
from app.db.database import get_db
from app.rag.ingest_state import get_ingest_state
from app.rag.tools import rag_status

router = APIRouter(tags=["config"])


@router.get("/config")
async def get_public_config(db: AsyncSession = Depends(get_db)) -> dict:
    counts = await rag_status(db)
    ingest = get_ingest_state()
    return {
        "llm_provider": settings.LLM_PROVIDER.value,
        "llm_model": (
            settings.ANTHROPIC_MODEL
            if settings.LLM_PROVIDER.value == "anthropic"
            else settings.LLM_MODEL
        ),
        "rag_ready": counts["episodes"] > 0 and counts["chunks"] > 0,
        "rag_phase": ingest.phase.value,
    }
