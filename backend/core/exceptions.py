"""Shared domain and infrastructure exceptions."""


class WorkspaceError(Exception):
    """Base exception for all workspace backend errors."""


class ConfigurationError(WorkspaceError):
    """Raised when required configuration or API credentials are missing or invalid."""


class LLMProviderError(WorkspaceError):
    """Raised when an LLM call fails or returns an unusable response."""


class EmbeddingProviderError(WorkspaceError):
    """Raised when embedding generation fails."""


class StorageError(WorkspaceError):
    """Raised when SQLite or ChromaDB persistence encounters an error."""


class DocumentNotFoundError(WorkspaceError):
    """Raised when a requested source document ID does not exist."""


class UnsupportedMediaTypeError(WorkspaceError):
    """Raised when an uploaded file extension or MIME type is not supported."""


class DocumentParsingError(WorkspaceError):
    """Raised when PDF/DOCX extraction or OCR fails."""


class TranscriptionError(WorkspaceError):
    """Raised when Speech-to-Text audio transcription fails."""
