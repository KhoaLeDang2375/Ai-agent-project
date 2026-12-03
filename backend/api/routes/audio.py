import uuid
from pathlib import Path
from typing import Optional

from fastapi import APIRouter, File, Form, UploadFile

from backend.api.dependencies import SettingsDep, WorkspaceServiceDep
from backend.api.schemas import AudioTranscribeResponse
from backend.core.exceptions import UnsupportedMediaTypeError, WorkspaceError
from backend.core.models import SourceType
from backend.services.ingestion_service import IngestionService

router = APIRouter(prefix="/api/v1/audio", tags=["Audio"])

_UPLOAD_CHUNK_BYTES = 1024 * 1024


@router.post(
    "/transcribe",
    response_model=AudioTranscribeResponse,
    summary="Transcribe a short voice-chat audio clip into text",
)
async def transcribe_audio(
    settings: SettingsDep,
    workspace: WorkspaceServiceDep,
    file: UploadFile = File(...),
    language: Optional[str] = Form(default="vi"),
) -> AudioTranscribeResponse:
    safe_name = Path(file.filename or "voice.wav").name
    if IngestionService.detect_source_type(safe_name) != SourceType.AUDIO:
        raise UnsupportedMediaTypeError(
            f"File '{safe_name}' không phải định dạng âm thanh được hỗ trợ."
        )

    settings.uploads_dir.mkdir(parents=True, exist_ok=True)
    tmp_file = settings.uploads_dir / f"_voice_{uuid.uuid4().hex}_{safe_name}"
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

        result = await workspace.atranscribe_voice(
            tmp_file,
            original_filename=safe_name,
            language=language,
        )
        return AudioTranscribeResponse(
            text=result.full_text,
            duration_sec=result.duration_sec,
            provider_used=result.provider_used,
        )
    finally:
        await file.close()
        tmp_file.unlink(missing_ok=True)
