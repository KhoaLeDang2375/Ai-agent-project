import asyncio
import uuid
from pathlib import Path

from fastapi import APIRouter, File, UploadFile, status

from backend.api.dependencies import (
    IngestionServiceDep,
    SettingsDep,
    WorkspaceServiceDep,
)
from backend.api.schemas import DeleteResponse, SourceListResponse
from backend.core.exceptions import DocumentNotFoundError, WorkspaceError
from backend.core.models import SourceDocument
from backend.services.ingestion_service import IngestionService

router = APIRouter(prefix="/api/v1/sources", tags=["Sources"])

_UPLOAD_CHUNK_BYTES = 1024 * 1024  # 1 MB


@router.post(
    "/upload",
    response_model=SourceDocument,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and index a PDF, DOCX, or Audio file",
)
async def upload_source(
    settings: SettingsDep,
    ingestion_service: IngestionServiceDep,
    file: UploadFile = File(...),
) -> SourceDocument:
    safe_name = Path(file.filename or "upload.bin").name
    IngestionService.detect_source_type(safe_name)

    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    tmp_file = settings.uploads_dir / f"_tmp_{uuid.uuid4().hex}_{safe_name}"
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    total_bytes = 0

    try:
        with open(tmp_file, "wb") as out_f:
            while True:
                chunk = await file.read(_UPLOAD_CHUNK_BYTES)
                if not chunk:
                    break
                total_bytes += len(chunk)
                if total_bytes > max_bytes:
                    raise WorkspaceError(
                        f"Kích thước tệp vượt quá giới hạn {settings.MAX_UPLOAD_SIZE_MB} MB."
                    )
                out_f.write(chunk)

        return await ingestion_service.aingest_file(
            tmp_file,
            original_filename=safe_name,
            copy_to_uploads=True,
        )
    finally:
        await file.close()
        tmp_file.unlink(missing_ok=True)


@router.get(
    "",
    response_model=SourceListResponse,
    summary="List all uploaded workspace sources",
)
async def list_sources(workspace: WorkspaceServiceDep) -> SourceListResponse:
    items = await asyncio.to_thread(workspace.sqlite_repo.list_documents)
    total_chunks = await asyncio.to_thread(workspace.chroma_repo.count)
    return SourceListResponse(items=items, total_chunks=total_chunks)


@router.get(
    "/{doc_id}",
    response_model=SourceDocument,
    summary="Get metadata for a single source document",
)
async def get_source(
    doc_id: str,
    workspace: WorkspaceServiceDep,
) -> SourceDocument:
    doc = await asyncio.to_thread(workspace.sqlite_repo.get_document, doc_id)
    if doc is None:
        raise DocumentNotFoundError(f"Không tìm thấy tài liệu: {doc_id}")
    return doc


@router.delete(
    "/{doc_id}",
    response_model=DeleteResponse,
    summary="Delete a source document and its vectors",
)
async def delete_source(
    doc_id: str,
    ingestion_service: IngestionServiceDep,
) -> DeleteResponse:
    deleted = await ingestion_service.adelete_source(doc_id)
    if not deleted:
        raise DocumentNotFoundError(f"Không tìm thấy tài liệu: {doc_id}")
    return DeleteResponse(deleted=True, id=doc_id)
