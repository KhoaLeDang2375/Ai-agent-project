from fastapi import FastAPI, Request, status
from fastapi.responses import JSONResponse

from backend.api.schemas import ErrorResponse
from backend.core.exceptions import (
    ConfigurationError,
    DocumentNotFoundError,
    DocumentParsingError,
    EmbeddingProviderError,
    LLMProviderError,
    StorageError,
    TranscriptionError,
    UnsupportedMediaTypeError,
    WorkspaceError,
)


def _error_response(
    request: Request,
    status_code: int,
    error_code: str,
    message: str,
) -> JSONResponse:
    request_id = getattr(request.state, "request_id", None)
    payload = ErrorResponse(
        error_code=error_code,
        message=message,
        request_id=request_id,
    )
    return JSONResponse(status_code=status_code, content=payload.model_dump())


def register_exception_handlers(app: FastAPI) -> None:
    """Map typed domain and infrastructure exceptions to HTTP status codes."""

    @app.exception_handler(DocumentNotFoundError)
    async def handle_not_found(request: Request, exc: DocumentNotFoundError):
        return _error_response(
            request, status.HTTP_404_NOT_FOUND, "not_found", str(exc)
        )

    @app.exception_handler(UnsupportedMediaTypeError)
    async def handle_unsupported_media(
        request: Request, exc: UnsupportedMediaTypeError
    ):
        return _error_response(
            request,
            status.HTTP_415_UNSUPPORTED_MEDIA_TYPE,
            "unsupported_media_type",
            str(exc),
        )

    @app.exception_handler(DocumentParsingError)
    async def handle_parsing_error(request: Request, exc: DocumentParsingError):
        return _error_response(
            request,
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "document_parsing_error",
            str(exc),
        )

    @app.exception_handler(TranscriptionError)
    async def handle_transcription_error(
        request: Request, exc: TranscriptionError
    ):
        return _error_response(
            request,
            status.HTTP_422_UNPROCESSABLE_CONTENT,
            "transcription_error",
            str(exc),
        )

    @app.exception_handler(ConfigurationError)
    async def handle_config_error(request: Request, exc: ConfigurationError):
        return _error_response(
            request,
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "configuration_error",
            str(exc),
        )

    @app.exception_handler(LLMProviderError)
    async def handle_llm_error(request: Request, exc: LLMProviderError):
        return _error_response(
            request, status.HTTP_502_BAD_GATEWAY, "llm_provider_error", str(exc)
        )

    @app.exception_handler(EmbeddingProviderError)
    async def handle_embedding_error(
        request: Request, exc: EmbeddingProviderError
    ):
        return _error_response(
            request,
            status.HTTP_502_BAD_GATEWAY,
            "embedding_provider_error",
            str(exc),
        )

    @app.exception_handler(StorageError)
    async def handle_storage_error(request: Request, exc: StorageError):
        return _error_response(
            request,
            status.HTTP_500_INTERNAL_SERVER_ERROR,
            "storage_error",
            str(exc),
        )

    @app.exception_handler(WorkspaceError)
    async def handle_workspace_error(request: Request, exc: WorkspaceError):
        return _error_response(
            request, status.HTTP_400_BAD_REQUEST, "workspace_error", str(exc)
        )
