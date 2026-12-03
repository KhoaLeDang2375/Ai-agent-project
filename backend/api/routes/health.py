import asyncio

from fastapi import APIRouter

from backend.api.dependencies import SettingsDep, WorkspaceServiceDep
from backend.api.schemas import HealthResponse
from backend.core.models import SourceStatus

router = APIRouter(prefix="/api/v1", tags=["Health"])


@router.get(
    "/health",
    response_model=HealthResponse,
    summary="Check backend health and model configuration",
)
async def get_health(
    settings: SettingsDep,
    workspace: WorkspaceServiceDep,
) -> HealthResponse:
    docs = await asyncio.to_thread(workspace.sqlite_repo.list_documents)
    ready_count = sum(1 for d in docs if d.status == SourceStatus.READY)
    total_chunks = await asyncio.to_thread(workspace.chroma_repo.count)
    return HealthResponse(
        status="ok",
        groq_configured=bool(settings.GROQ_API_KEY.strip()),
        stt_provider=settings.STT_PROVIDER,
        embedding_model=settings.EMBEDDING_MODEL,
        ready_sources=ready_count,
        indexed_chunks=total_chunks,
    )
