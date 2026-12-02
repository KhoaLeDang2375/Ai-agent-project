"""Core configuration, domain models, and shared exceptions."""

from backend.core.config import Settings, get_settings, resolve_device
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
from backend.core.models import (
    ChatMessage,
    ChatSession,
    ChildChunkRecord,
    PageOrSegment,
    RetrievedContext,
    SourceDocument,
    SourceStatus,
    SourceType,
)

__all__ = [
    "Settings",
    "get_settings",
    "resolve_device",
    "WorkspaceError",
    "ConfigurationError",
    "LLMProviderError",
    "EmbeddingProviderError",
    "StorageError",
    "DocumentNotFoundError",
    "UnsupportedMediaTypeError",
    "DocumentParsingError",
    "TranscriptionError",
    "SourceType",
    "SourceStatus",
    "PageOrSegment",
    "SourceDocument",
    "ChildChunkRecord",
    "RetrievedContext",
    "ChatSession",
    "ChatMessage",
]
