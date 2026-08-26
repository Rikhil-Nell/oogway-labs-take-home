from fastapi import APIRouter, Depends
from sqlmodel.ext.asyncio.session import AsyncSession

from app.agents.provider import list_provider_options, model_for_provider
from app.core.config import settings
from app.db.database import get_db
from app.rag.ingest_state import get_ingest_state
from app.rag.tools import rag_status

router = APIRouter(tags=["config"])


@router.get("/config")
async def get_public_config(db: AsyncSession = Depends(get_db)) -> dict:
    ingest = get_ingest_state()
    rag_ready = False
    try:
        counts = await rag_status(db)
        rag_ready = counts["episodes"] > 0 and counts["chunks"] > 0
    except Exception:
        pass

    default_provider = settings.LLM_PROVIDER
    return {
        "llm_provider": default_provider.value,
        "llm_model": model_for_provider(default_provider),
        "default_llm_provider": default_provider.value,
        "llm_providers": list_provider_options(),
        "rag_ready": rag_ready,
        "rag_phase": ingest.phase.value,
    }
