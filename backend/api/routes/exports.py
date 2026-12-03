from fastapi import APIRouter
from fastapi.responses import FileResponse

from backend.api.dependencies import WorkspaceServiceDep

router = APIRouter(prefix="/api/v1/exports", tags=["Exports"])


@router.get(
    "/{filename}",
    summary="Download an exported DOCX or Markdown research report",
)
async def download_export(
    filename: str,
    workspace: WorkspaceServiceDep,
) -> FileResponse:
    file_path = workspace.resolve_export_file(filename)
    suffix = file_path.suffix.lower()
    if suffix == ".md":
        media_type = "text/markdown; charset=utf-8"
    else:
        media_type = (
            "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
        )
    return FileResponse(
        path=str(file_path),
        media_type=media_type,
        filename=file_path.name,
    )
